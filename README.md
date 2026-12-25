<<<<<<< HEAD
=======
# Fraud
Credit card fraud
>>>>>>> 160ca501a1ae99f9d484b132281a48f5bc72c4c6
# Credit Card Fraud: Who Falls Victim, and How to Stop It

An end-to-end fraud analytics project: **SQL (PostgreSQL)** to find the patterns, **Python machine learning** to rank suspicious transactions, an **alerting and card-freeze workflow**, and a **Tableau dashboard** that tells the story.

<<<<<<< HEAD
![Dashboard](images/fraud_story_dashboard.png)
=======
>>>>>>> 160ca501a1ae99f9d484b132281a48f5bc72c4c6

**Live dashboard:** [Tableau Public](https://public.tableau.com/app/profile/angelneke.grayson/viz/DebitCardFraud/Dashboard1) &nbsp;|&nbsp; 

> **Important:** the data is a **simulated** Kaggle dataset, so patterns here are cleaner than real-world fraud. Treat the results as a demonstration of method, not as benchmarks. See [Limitations](#limitations).

---

## The business question

A fraud team can only review so many alerts, and a customer who isn't reached can lose money fast. This project asks:

1. **Who** is most exposed to card fraud, and when and where does it happen?
2. **How well** can a model rank transactions so investigators review the riskiest first?
3. **What** prevention steps (alerts, extra verification, freezing a card) protect customers, and what do they cost in customer friction?

## Key findings

All numbers come from the full dataset (1,852,394 transactions) unless noted.

| Finding | Result |
|---|---|
| Overall fraud | 9,651 fraud transactions (0.52%), about $5.1M lost, average fraud charge about $531 |
| When | **85%** of fraud happens between 10pm and 4am, which is only 23% of all purchases (fraud rate peaks at about 2.6% during the 10pm and 11pm hours and runs 1.3% overnight, versus about 0.1% in the daytime) |
| How much | Purchases of **$300+** are about 2% of volume but **65%** of fraud |
| What | Three categories (online shopping, online misc, in-store shopping) make up **80%** of fraud dollars |
| Online vs in-person | Online fraud is 1.21% of transactions versus 0.39% in person, about 3 times the risk |
| Who | Fraud is **0.65%** of transactions for customers 65+ versus **0.50%** for under 65 (ages 50-64 are also high at 0.67%) |
| Why | Fraud events per card are about the same (9.3 for 65+ versus 9.7 for under 65) and **98% of cards were hit at least once**. Older customers make fewer normal purchases (about 1,360 versus 1,960 per card), so fraud is a larger share of their activity |
| Where | Geography mostly tracks where people shop. In-person fraud rates across states with 10,000+ transactions range only from about 0.27% to 0.55% |

**A note on the "who" finding:** older customers do **not** get hit more often per card in this data. The rate is higher because their normal activity is lower. The dashboard says this directly instead of overstating the claim.

## Model results (held-out test period)

The model trains on January 2019 to June 2020 and is tested on **June 21 to December 31, 2020**: 555,719 transactions, 2,145 of them fraud. Reviewing the top N scored transactions per day:

| Alerts reviewed per day | Precision (alerts that are fraud) | Recall (fraud caught) | Fraud dollars caught |
|---|---|---|---|
| 5 | 81% | 37% | 42% |
| 10 | 68% | 62% | 70% |
| **20** | **47%** | **86%** | **93%** |
| 50 | 22% | 97% | 99.5% |
| 100 | 11% | 99% | 99.9% |

Top drivers of the model's score (permutation importance): transaction amount, gas/transport category, grocery (in-store) category, hour of day, customer age, and the overnight flag. These match the patterns found in SQL.

## Prevention options for customers 65+ (test period)

Each option is measured as if it ran **at the time of the transaction**. "Flagged" means the transaction would be held or questioned.

| Option | Fraud $ stopped or flagged | Legitimate transactions interrupted per day |
|---|---|---|
| Model alerts (standard cutoffs) | 99.7% | 1.2 |
| Model alerts with lower cutoffs for 65+ | 99.9% | 7.4 |
| Extra verification: night and $300+ | 80.3% | 2.4 |
| Confirm online purchases $300+ | 64.0% | 3.1 |
| Freeze the card after the first high-risk alert | 87.4% | 0.07 |

**Takeaway:** tighter thresholds catch slightly more fraud but interrupt about six times as many legitimate customers, while freezing after the first high-risk alert stops most of the dollars with almost no friction, because fraud arrives in bursts on the same card.

## Auto-freeze if the customer doesn't respond

A high-risk alert sends a text and a call ("press 1 if this was you, 2 if it was not"). A "not me" reply freezes the card; an "it was me" reply unfreezes it; **no reply within 15 minutes freezes the card automatically**, with a text explaining how to unfreeze it.

| Policy | Fraud $ stopped (95% range) | Customers frozen by mistake per day |
|---|---|---|
| A. Alert only | 0% | 0 |
| B. Freeze only if the customer says "not me" | 63.8% (59.8% to 68.0%) | 0 |
| **C. B plus auto-freeze when there is no reply** | **84.9% (84.5% to 85.3%)** | 0.6 |

The dataset contains no customer replies, so reply behavior is **assumed** (typical reply about 10 minutes, 25% of customers never reply, a freeze reviewed after 4 hours). These settings are at the top of the Part 4 notebook and can be changed.

---

## Tech stack

| Area | Tools |
|---|---|
| Database | PostgreSQL, pgAdmin 4 |
| SQL | Views, `CASE`, `GROUP BY`, window functions (`LAG`, rolling counts, running averages) |
| Python | pandas, NumPy, SQLAlchemy, psycopg2, scikit-learn, matplotlib, seaborn, JupyterLab |
| Machine learning | Logistic regression baseline, gradient boosting (scikit-learn `HistGradientBoostingClassifier`), time-based validation, permutation importance, optional SHAP |
| Alerting | Twilio REST API for texts and calls (dry run by default), Flask webhook for replies |
| Visualization | Tableau Public, plus a static dashboard image |

## How it works

```
Kaggle CSVs
   |  import (pgAdmin)
   v
PostgreSQL  --  raw_transactions -> clean_transactions (view) -> features (table)
   |
   +--> Part 1  SQL analysis + charts + Tableau CSVs
   +--> Part 2  ML model -> fraud_gb.joblib, capacity table, importance
   +--> Part 3  alert tiers, expected performance, text/call messages
   +--> Age     age-risk and prevention-option tables
   +--> Part 4  card-freeze action + simulation (+ optional reply webhook)
   v
Tableau dashboard
```

**SQL layer.** `raw_transactions` holds the imported files with a `split` column (`train` or `test`). The `clean_transactions` view derives the hour, day of week, customer age at transaction time, amount bucket, and customer-to-merchant distance (haversine formula). The `features` table adds behavior features with window functions: minutes since the card's previous transaction, transactions in the previous 24 hours, and the amount compared with the card's running average. Each feature only looks at earlier transactions, so the model never sees the future.

**Model.** The training file is used for training (the most recent 20% of it for validation) and the later test file for final evaluation, so the evaluation mimics deployment on new data. Metrics are precision-recall AUC and recall at a fixed review capacity, not accuracy, because a model that never alerts is 99.5% accurate.

**Alert tiers.** Cutoffs are chosen on the validation period only. The CALL tier (text plus call) targets about 90% precision and the TEXT tier about 50%. Expected performance is reported with 95% ranges from resampling test days 2,000 times. Safeguards: one call per card per day, daily caps on texts and calls, and a dry-run mode.

## Repository structure

```
.
├── README.md
├── images/
│   └── fraud_story_dashboard.png
├── sql/                               # saved queries: tables, views, feature table, analysis
├── notebooks/
│   ├── fraud_analysis_part1.ipynb     # connect to Postgres, SQL breakdowns, charts, Tableau CSVs
│   ├── fraud_ml_part2_sklearn.ipynb   # model training, evaluation, capacity table, importance
│   ├── fraud_alerts_part3.ipynb       # alert tiers, expected performance, text and call messages
│   ├── fraud_age_dashboard_prep.ipynb # age-risk and prevention-option tables
│   └── fraud_freeze_action_part4.ipynb# auto-freeze workflow and simulation
├── src/
│   └── fraud_reply_webhook.py         # optional: receives customer replies from Twilio
├── tableau_data/                      # small summary CSVs used by the dashboard
└── .gitignore                         # excludes raw data, model file, credentials
```

## How to run it

**1. Get the data.** Download `fraudTrain.csv` and `fraudTest.csv` from Kaggle ([kartik2112/fraud-detection](https://www.kaggle.com/datasets/kartik2112/fraud-detection)). The raw files are not included in this repository because of their size.

**2. Set up Postgres.** Create a database and a schema, create `raw_transactions` with the same columns as the CSV plus a leading index column (`row_id`), and import both files with pgAdmin's Import/Export tool (header on, comma delimiter). Add a `split` column and mark rows `train` or `test`. Then run the SQL in `sql/` to create the `clean_transactions` view and the `features` table.

**3. Install packages** (Python 3.10 or newer):

```
pip install pandas numpy sqlalchemy psycopg2-binary scikit-learn matplotlib seaborn joblib requests
```

**4. Run the notebooks in order:** Part 1, Part 2, Part 3, the age notebook, then Part 4. Edit the connection settings (database name, port, user) in each notebook's first cell. Passwords are entered when prompted and are never saved in the files. Part 2 saves `fraud_gb.joblib`, which the later notebooks load.

**5. Optional: real texts and calls.** Notebooks 3 and 4 run in **dry-run mode** and only print messages. To send real messages, set `DRY_RUN = False` and supply your Twilio credentials when prompted (or as environment variables). Use your own phone number. To receive customer replies, run `src/fraud_reply_webhook.py` behind a public URL (see the notes at the top of that file).

**6. Build the dashboard.** Connect the CSVs in `tableau_data/` as separate data sources in Tableau and follow the layout in the dashboard image.

## Limitations

- **Simulated data.** The sharp overnight pattern and near-perfect recall are cleaner than real fraud. Real-world precision and recall would be lower.
- **Replay, not live scoring.** The alerting notebook replays test-period transactions in time order. Scoring live transactions would need the same card-history features computed in real time.
- **Assumed customer behavior.** The auto-freeze results depend on assumed reply rates and timing (listed above). A pilot with real customers would replace them.
- **Prevention percentages are best-case.** "Stopped or flagged" assumes the check runs before a transaction is approved and that customers respond as modeled.
- **No customer contact data.** The dataset has no phone numbers, so the reply webhook applies replies to the most recent unanswered alert. A real system would look customers up by phone number and would need their consent.
- **Small states.** A few states have too few transactions for reliable rates, so the maps filter them.
- **Age findings are about rate, not frequency.** Older customers are not hit more often per card here; fraud is a larger share of their smaller activity.

## What this project demonstrates

- Designing a SQL pipeline from raw files to a model-ready table, with window functions that avoid using future data
- Handling a heavily imbalanced problem with time-based evaluation and the right metrics
- Turning a model score into an operational decision (alert tiers, review capacity, card freezes) and measuring the trade-off with customer friction
- Reporting uncertainty (bootstrap ranges) and stating assumptions honestly
- Communicating results with a clear dashboard

## Next steps

- Replace assumed reply behavior with data from a small pilot
- Add real-time feature computation and a scoring API
- Monitor precision monthly and retrain when it drops
- Extend to a second dataset (for example, a real-world card fraud dataset) to test generalization

## Author

**Angelneke Grayson**
<<<<<<< HEAD



=======
>>>>>>> 160ca501a1ae99f9d484b132281a48f5bc72c4c6
