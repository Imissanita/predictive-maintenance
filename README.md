# Predictive Maintenance and Technician Scheduling

**Status: Step 1 of 6 (data loading and SQL analysis).**

## About the data
This project uses the **AI4I 2020 Predictive Maintenance Dataset** from the UCI
Machine Learning Repository (https://doi.org/10.24432/C5HS5C).

**The dataset is synthetic.** It was generated to imitate industrial machines and
does not come from a real factory. Results show how a method works. They do not
prove how real machines behave.

## Set up
1. Download the dataset from UCI and put `ai4i2020.csv` in the `data` folder.
2. Start MySQL (in XAMPP, press Start next to MySQL).
3. Install the packages: `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and enter your MySQL user and password.

## Run Step 1
```
python src/load_data.py       # checks the CSV and loads it into MySQL
python src/run_analysis.py    # runs the SQL and saves results in output/
python -m pytest              # runs the tests
```
Loading again replaces the old rows, so it is safe to repeat.
The tests use a separate database, `maintenance_test`, and delete it afterwards.

## Limitations so far
- "Machine type" (L, M, H) is the product quality variant in the dataset, not a
  brand or model of machine.
- Each row is a separate reading. The file has no dates or machine histories, so
  it cannot show how one machine changes over time.
- The SQL shows which conditions go together with failures. It does not prove
  that a condition causes them.
