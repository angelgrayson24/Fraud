"""
OPTIONAL: receives customer replies from Twilio and updates the fraud alert tables.

Handles
  POST /sms          text replies:  1 / YES (it was me), 2 / NO / FRAUD (not me), UNFREEZE
  POST /voice-gather phone keypad:  1 = it was me, 2 = not me

What it updates (the same tables the Part 4 notebook creates)
  alert_responses  -> status becomes CONFIRMED_OK or REPORTED_FRAUD
  card_actions     -> adds a FREEZE or UNFREEZE row

Run it
  1) In Terminal (use your real password and pick your own secret key):
       export FRAUD_DB_URL="postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5433/fraud_db"
       export WEBHOOK_KEY="pick-a-long-random-string"
       python3 fraud_reply_webhook.py
  2) Twilio must reach this program from the internet. For testing, a tunnel such as ngrok
     (ngrok http 5000) gives you a public https address.
  3) In Twilio, set your number's incoming-message webhook to
       https://YOUR-TUNNEL/sms?key=pick-a-long-random-string
     and pass gather_url="https://YOUR-TUNNEL/voice-gather?key=..." to call_twiml() in the notebook.

DEMO LIMITATION: the dataset has no customer phone numbers, so a reply is applied to the most
recent unanswered alert. A real system must look the alert up by the customer's phone number.
For production, also verify Twilio's request signature (twilio.request_validator) and use HTTPS.
"""
import os
import uuid
from datetime import datetime

from flask import Flask, Response, abort, request
from sqlalchemy import create_engine, text

DB_URL = os.environ.get("FRAUD_DB_URL")
SCHEMA = os.environ.get("FRAUD_SCHEMA", '"Credit_card_fraud"')
WEBHOOK_KEY = os.environ.get("WEBHOOK_KEY")

app = Flask(__name__)
engine = create_engine(DB_URL) if DB_URL else None

IT_WAS_ME = {"1", "YES", "Y", "ME"}
NOT_ME = {"2", "NO", "N", "FRAUD", "NOT ME"}


def db_all(sql, params=None):
    with engine.connect() as conn:
        return conn.execute(text(sql), params or {}).fetchall()


def db_run(sql, params=None):
    with engine.begin() as conn:
        conn.execute(text(sql), params or {})


def is_frozen(cc_num):
    rows = db_all(f"SELECT action FROM {SCHEMA}.card_actions WHERE cc_num = :c "
                  f"ORDER BY created_at DESC LIMIT 1", {"c": cc_num})
    return bool(rows) and rows[0][0] == "FREEZE"


def log_action(cc_num, action, reason, alert_id):
    db_run(f"INSERT INTO {SCHEMA}.card_actions (action_id, cc_num, action, reason, alert_id, created_at) "
           f"VALUES (:i, :c, :a, :r, :al, :t)",
           {"i": uuid.uuid4().hex, "c": cc_num, "a": action, "r": reason, "al": alert_id, "t": datetime.now()})


def apply_reply(raw_reply):
    """Apply a customer's reply to the most recent unanswered alert. Returns the message to send back."""
    reply = (raw_reply or "").strip().upper()
    rows = db_all(f"SELECT alert_id, cc_num FROM {SCHEMA}.alert_responses "
                  f"WHERE status IN ('PENDING', 'AUTO_FROZEN', 'ESCALATED_CALL') "
                  f"ORDER BY sent_at DESC LIMIT 1")
    if not rows:
        return "We could not find an alert waiting for a reply."
    alert_id, cc_num = rows[0][0], rows[0][1]
    last4 = str(cc_num)[-4:]

    if reply in NOT_ME:
        db_run(f"UPDATE {SCHEMA}.alert_responses SET status = 'REPORTED_FRAUD', replied_at = :t, reply_text = :x "
               f"WHERE alert_id = :i", {"t": datetime.now(), "x": raw_reply, "i": alert_id})
        if not is_frozen(cc_num):
            log_action(cc_num, "FREEZE", "customer reported fraud", alert_id)
        return f"Thank you. Your card ending {last4} is frozen. We will contact you about a replacement."
    if reply in IT_WAS_ME or reply == "UNFREEZE":
        db_run(f"UPDATE {SCHEMA}.alert_responses SET status = 'CONFIRMED_OK', replied_at = :t, reply_text = :x "
               f"WHERE alert_id = :i", {"t": datetime.now(), "x": raw_reply, "i": alert_id})
        if is_frozen(cc_num):
            log_action(cc_num, "UNFREEZE", "customer confirmed the transaction", alert_id)
        return f"Thank you. Your card ending {last4} is active."
    return "Reply 1 if the charge was you, 2 if it was not you."


def check_key():
    if not WEBHOOK_KEY or request.args.get("key") != WEBHOOK_KEY:
        abort(403)


@app.post("/sms")
def sms():
    check_key()
    message = apply_reply(request.form.get("Body", ""))
    return Response(f"<Response><Message>{message}</Message></Response>", mimetype="text/xml")


@app.post("/voice-gather")
def voice_gather():
    check_key()
    message = apply_reply(request.form.get("Digits", ""))
    return Response(f'<Response><Say voice="alice">{message}</Say></Response>', mimetype="text/xml")


if __name__ == "__main__":
    if not (DB_URL and WEBHOOK_KEY):
        raise SystemExit("Set FRAUD_DB_URL and WEBHOOK_KEY first (see the notes at the top of this file).")
    app.run(host="0.0.0.0", port=5000)
