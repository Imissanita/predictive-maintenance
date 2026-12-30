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
Not filled in yet. Run `run_all.py` on the real dataset and copy your own numbers here.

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
