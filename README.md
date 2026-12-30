# Predictive Maintenance and Technician Scheduling

Predicts which machines are likely to fail, then assigns technicians to machines
across shifts at the lowest expected cost.

**Tools:** MySQL, Python, pandas, scikit-learn, PuLP, Streamlit

## About the data
AI4I 2020 Predictive Maintenance Dataset, UCI Machine Learning Repository
(https://doi.org/10.24432/C5HS5C).

**The dataset is synthetic.** It was generated to imitate industrial machines and
does not come from a real factory.

## Set up
1. Download the dataset from UCI and put `ai4i2020.csv` in the `data` folder.
2. Start MySQL (in XAMPP, press Start next to MySQL).
3. Run `pip install -r requirements.txt`
4. If your MySQL has a password, copy `.env.example` to `.env` and enter it there.

## Run
```
python run_all.py                    # all steps, in order
python -m streamlit run app.py       # dashboard
python -m pytest                     # tests
```

## How it works
| Step | File | What it does |
|---|---|---|
| 1 | `src/load_data.py`, `sql/` | Checks the CSV, loads MySQL, calculates failure rates |
| 2-3 | `src/train_model.py` | Compares logistic regression with random forest |
| 4 | `src/schedule.py` | Assigns technicians with PuLP |
| 5 | `src/compare_schedules.py` | Compares schedules on 20 random groups of machines |
| 6 | `app.py` | Dashboard with editable costs, skills and shift limits |

**Prediction.** The failure-type columns are never used as inputs, because they are
only known after a failure. Class weights make the rare failures count more in
training, and calibration then corrects the predicted risks. The model and the alert
threshold are chosen by cross-validation on 80% of the rows. The other 20% is used
only for the final scores.

**Scheduling.** The model minimizes labor cost plus expected failure cost
(risk x cost of a failure). Each machine is serviced at most once, only by a
qualified technician, within shift hours and each technician's shift limit.
Waiting for a later shift adds risk.

**Comparison.** All schedules follow the same limits and cost formula:
- *Optimized:* the PuLP schedule
- *FCFS, all:* every machine in arrival order, ignoring risk
- *FCFS, alerts only:* only machines the model flagged, in arrival order. This is
  the fairer comparison, because it also uses the prediction.
- *No maintenance*

## Results
From running the project on the full dataset (10,000 readings, 339 failures, 3.39%).

**Failure rates (SQL)**
- By product type: L 3.92%, M 2.77%, H 2.09%.
- Tool wear: 2.2% to 2.7% in every band below 200 minutes, then 15.1% from 200 to 249 minutes.
- Torque: 0.56% at 30-39 Nm, but 38.7% at 60-69 Nm. Very low torque is also risky.
- Label problems: 9 failures have no reason, and 18 readings have a reason but no failure.

**Predicting failure** (2,000 test rows, 68 failures)

| Model | Precision | Recall | F1 | PR-AUC |
|---|---|---|---|---|
| Logistic regression | 0.508 | 0.471 | 0.489 | 0.466 |
| Random forest (chosen by cross-validation) | 0.903 | 0.824 | 0.862 | 0.864 |
| Random guessing | | | | 0.034 |

The random forest found 56 of 68 failures, with 6 false alarms.

**Schedules** (average of 20 random groups of 60 machines, using the example costs)

| Schedule | Machines serviced | Expected cost | Cost with real outcomes |
|---|---|---|---|
| Optimized | 5.2 | 1,142 | 1,181 |
| FCFS, alerts only | 2.0 | 1,486 | 1,328 |
| FCFS, all | 21.9 | 4,158 | 4,290 |
| No maintenance | 0.0 | 4,392 | 4,600 |

- Most of the saving comes from the prediction. Servicing only the flagged machines
  already removes most of the cost.
- The optimized schedule was 11% cheaper than "alerts only" with real outcomes on average,
  but it was cheaper in only 4 of 20 groups and more expensive in 15. It pays for extra
  services most of the time, and gains a lot when one of them prevents a missed failure
  (it serviced 40 of 45 failures, against 36).
- The groups are drawn from the same 2,000 test rows, so they overlap. This is a small test.

## Assumptions
Every cost, wage, skill, shift limit, service time and the service success rate in
`config/assumptions.json` is an **invented example**. None come from the dataset or a
real company. The cost results depend on them.

## Limitations
- The data is synthetic, so good scores do not prove the method works in a factory.
- Each row is one reading with no date or machine history. The project treats each
  test row as one machine, in a random arrival order.
- The dataset does not say how soon a failure happens. The project assumes the risk
  is spread evenly over one planning day.
- "Machine type" (L, M, H) is the product quality variant in the dataset.
- Labor is paid only for service hours. Travel, parts and idle time are ignored.
- The optimized schedule is judged by the cost it minimizes, so it should win. The
  size of the difference matters more than the fact that it wins.
- SQL failure rates show association, not cause.
- `tests/simulated_data.py` makes fake rows to test the code. Never report results from it.
