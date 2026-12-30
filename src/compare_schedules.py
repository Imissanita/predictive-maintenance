"""Step 5: compare schedules on many random groups of machines, so the
answer does not depend on one lucky group.

Run:  python src/compare_schedules.py
"""
import pandas as pd

from db import ROOT
from schedule import compare, load_assumptions, pick_machines

GROUPS, MACHINES = 20, 60


def run(predictions, assumptions, groups=GROUPS, count=MACHINES):
    tables = []
    for seed in range(groups):
        table, _, status = compare(pick_machines(predictions, count, seed), assumptions)
        tables.append(table.reset_index().assign(group=seed, solver=status))
    return pd.concat(tables, ignore_index=True)


if __name__ == "__main__":
    out = ROOT / "output"
    results = run(pd.read_csv(out / "test_predictions.csv"), load_assumptions())
    results.to_csv(out / "schedule_comparison.csv", index=False)
    print(f"Average of {GROUPS} random groups of {MACHINES} machines")
    print("Costs use the ASSUMPTIONS in config/assumptions.json\n")
    print(results.groupby("schedule", sort=False).mean(numeric_only=True)
          .drop(columns="group").round(1).to_string())
    print("\nSolver status:", results.drop_duplicates("group").solver.value_counts().to_dict())
