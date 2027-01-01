"""Makes site/data.js from the files in output/.  Run:  python make_site.py"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"


def rates(file, column):
    t = pd.read_csv(OUT / f"{file}.csv")
    return [[x, int(n), int(f), float(r)] for x, n, f, r in
            zip(t[column].tolist(), t.total_readings, t.failures, t.failure_rate_pct)]


plans = pd.read_csv(OUT / "schedule_comparison.csv")
cost = plans.pivot(index="group", columns="schedule", values="cost_with_real_outcomes")
test = pd.read_csv(OUT / "test_predictions.csv")
mean = plans.groupby("schedule", sort=False)[["machines_serviced", "cost_with_real_outcomes"]].mean()
data = {
    "overall": pd.read_csv(OUT / "overall.csv").iloc[0].tolist(),
    "views": {"Tool wear (minutes)": rates("by_tool_wear", "wear_from_min"), "Torque (Nm)": rates("by_torque", "torque_from_nm"),
              "Speed (rpm)": rates("by_speed", "speed_from_rpm"),
              "Temperature gap (K)": rates("by_temperature_gap", "temp_gap_from_k"),
              "Product type": rates("by_machine_type", "machine_type")},
    "metrics": json.loads((OUT / "metrics.json").read_text()),
    "test": [[round(r, 4), int(f)] for r, f in zip(test.risk, test.machine_failure)],
    "plans": [[name, r.machines_serviced, r.cost_with_real_outcomes] for name, r in mean.iterrows()],
    "groups": len(cost), "optimized_wins": int((cost["Optimized"] < cost["FCFS, alerts only"] - 1).sum())}
(ROOT / "site" / "data.js").write_text("const DATA = " + json.dumps(data, separators=(",", ":")) + ";\n", encoding="utf-8")
