# Predictive maintenance

Live page: https://predictive-maintenance-site.vercel.app

This project predicts which machines may fail and then plans which technician should check them, and in which shift.

It uses MySQL, scikit-learn, PuLP and Streamlit, with the AI4I 2020 dataset from UCI. The dataset is synthetic, which means
it was made to look like factory data. It is not from a real factory.

## What came out

339 of the 10,000 readings are failures (3.39%).

- Tool wear matters most near the end. Failures stay around 2 to 3% below 200 minutes, then jump to 15%.
- Both very low and very high torque are risky. At 60-69 Nm, 39% of readings are failures.

Predicting failures on 2,000 test rows (68 failures):

| Model | Precision | Recall | F1 | PR-AUC |
|---|---|---|---|---|
| Logistic regression | 0.508 | 0.471 | 0.489 | 0.466 |
| Random forest | 0.903 | 0.824 | 0.862 | 0.864 |

Random forest found 56 of the 68 failures, with 6 false alarms. Guessing would give a PR-AUC of 0.034.

The schedule was compared with first come, first served (FCFS) on 20 random groups of 60 machines:

| Schedule | Average cost with real outcomes |
|---|---|
| Optimized with PuLP | 1,181 |
| FCFS, only machines with an alert | 1,328 |
| FCFS, all machines | 4,290 |
| No maintenance | 4,600 |

The optimized plan was 11% cheaper on average than checking only the alerts, but it won in just 4 of the 20 groups. It
usually costs a bit more, and saves a lot when it catches a failure the alerts missed. Most of the saving comes from the
prediction, not the scheduling.

## Run it

1. Download the dataset from https://doi.org/10.24432/C5HS5C and put `ai4i2020.csv` in `data`
2. Start MySQL. If it has a password, copy `.env.example` to `.env` and add it
3. Run:

```
pip install -r requirements.txt
python run_all.py
python -m streamlit run app.py
```

The results are saved in `output`, so the dashboard opens without MySQL. To only see it, run the first and last command.

`python -m pytest` runs the tests.

The `site` folder has a web version of the results. `python make_site.py` updates its data.

## Things to keep in mind

- All costs, wages, skills and shift limits are made-up examples. They are in `config/assumptions.json` and can be changed
  in the dashboard.
- The columns that say why a machine failed are not used for prediction, because they are only known after a failure.
- Each row is one reading with no date. The project treats each test row as a separate machine.
- The 20 groups come from the same test rows, so they overlap.
