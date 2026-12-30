"""Step 6: dashboard.  Run:  python -m streamlit run app.py"""
import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from schedule import compare, jobs_table, load_assumptions, pick_machines  # noqa: E402

OUT = ROOT / "output"
st.set_page_config(page_title="Predictive maintenance", layout="wide")
st.title("Predictive maintenance and technician scheduling")
st.caption("Data: UCI AI4I 2020. This dataset is synthetic, so results do not describe a real factory.")

if not (OUT / "metrics.json").exists() or not (OUT / "schedule_comparison.csv").exists():
    st.warning("No results yet. Run `python run_all.py` first, then refresh this page.")
    st.stop()

metrics = json.loads((OUT / "metrics.json").read_text())
predictions = pd.read_csv(OUT / "test_predictions.csv")
tab_sql, tab_model, tab_plan, tab_compare = st.tabs(
    ["Failure analysis", "Prediction", "Schedule", "Comparison"])

with tab_sql:
    overall = pd.read_csv(OUT / "overall.csv").iloc[0]
    a, b, c = st.columns(3)
    a.metric("Readings", f"{int(overall.total_readings):,}")
    b.metric("Failures", f"{int(overall.failures):,}")
    c.metric("Failure rate", f"{overall.failure_rate_pct:.2f}%")
    views = {"Machine type": ("by_machine_type", "machine_type"),
             "Tool wear (minutes, start of band)": ("by_tool_wear", "wear_from_min"),
             "Torque (Nm, start of band)": ("by_torque", "torque_from_nm"),
             "Speed (rpm, start of band)": ("by_speed", "speed_from_rpm"),
             "Temperature gap (K, start of band)": ("by_temperature_gap", "temp_gap_from_k")}
    choice = st.selectbox("Show failure rate by", list(views))
    file, column = views[choice]
    table = pd.read_csv(OUT / f"{file}.csv")
    st.bar_chart(table, x=column, y="failure_rate_pct", x_label=choice, y_label="Failure rate (%)")
    st.dataframe(table, hide_index=True)
    st.caption("Check total_readings: a rate from a small group is not reliable. "
               "These rates show what goes together with failure, not what causes it.")

with tab_model:
    st.write(f"Scores on {metrics['test_rows']:,} test rows the models never saw, "
             f"including {metrics['test_failures']} failures.")
    models = pd.DataFrame(metrics["models"]).T
    show = models[["precision", "recall", "f1", "pr_auc"]].astype(float)
    show.columns = ["Precision", "Recall", "F1", "PR-AUC"]
    st.dataframe(show.style.format("{:.3f}"))
    st.write(f"Random guessing would get a PR-AUC of about {metrics['pr_auc_of_guessing']:.3f}. "
             f"**{metrics['best_model']}** is used for scheduling, because it did better in "
             "cross-validation on the training rows.")
    counts = models[["true_alerts", "false_alerts", "missed_failures", "correct_no_alert"]].astype(int)
    counts.columns = ["Failures found", "False alarms", "Failures missed", "Correctly quiet"]
    st.dataframe(counts)
    st.caption("Precision: of the alerts, how many were real failures. "
               "Recall: of the real failures, how many were found. F1 balances the two. "
               "Accuracy is left out because always saying 'no failure' would look good.")

with tab_plan:
    st.info("Everything you can edit here is an ASSUMPTION. The starting numbers are invented examples.")
    base = load_assumptions()
    left, right = st.columns(2)
    count = left.slider("Number of machines", 10, 100, 60, 10)
    seed = right.number_input("Random group number", 0, 10_000, 0)
    st.subheader("Technicians and skills")
    techs = st.data_editor(pd.DataFrame(base["technicians"]), num_rows="dynamic", hide_index=True, key="techs")
    x, y = st.columns(2)
    x.subheader("Shift limits")
    shifts = x.data_editor(pd.DataFrame(base["shifts"]), num_rows="dynamic", hide_index=True, key="shifts")
    y.subheader("Machine costs")
    types = y.data_editor(pd.DataFrame(base["machine_types"]), hide_index=True,
                          disabled=["machine_type"], key="types")
    success = st.slider("Chance that a service prevents the failure", 0.0, 1.0,
                        float(base["service_success"]), 0.05)
    edited = {**base, "technicians": techs.to_dict("records"), "shifts": shifts.to_dict("records"),
              "machine_types": types.to_dict("records"), "service_success": success}
    if st.button("Make schedule", type="primary"):
        machines = pick_machines(predictions, count, int(seed))
        try:
            with st.spinner("Finding the cheapest schedule..."):
                table, jobs, status = compare(machines, edited)
        except (ValueError, RuntimeError) as error:
            st.error(str(error))
        else:
            st.write(f"Solver status: **{status}**")
            st.dataframe(jobs_table(machines, jobs, edited), hide_index=True,
                         column_config={"Predicted risk": st.column_config.NumberColumn(format="percent")})
            st.subheader(f"Same machines, different schedules ({base['currency']})")
            st.dataframe(table.style.format("{:,.0f}"))
            st.caption("Machines are left out when servicing them would cost more than it is expected to save.")

with tab_compare:
    results = pd.read_csv(OUT / "schedule_comparison.csv")
    mean = results.groupby("schedule", sort=False).mean(numeric_only=True).drop(columns="group")
    st.write(f"Average of {results.group.nunique()} random groups of machines, "
             "using the saved assumptions in `config/assumptions.json`.")
    chart = mean[["labor_cost", "expected_failure_cost"]].rename(
        columns={"labor_cost": "Labor", "expected_failure_cost": "Expected failure cost"})
    st.bar_chart(chart, horizontal=True, x_label="", y_label="", sort=False)
    st.dataframe(mean.style.format("{:,.1f}"))
    st.caption("FCFS = first come, first served. 'All' takes every machine in arrival order. "
               "'Alerts only' takes just the machines the model flagged.")
    st.caption("The optimized schedule minimizes this same expected cost, so it cannot do worse on it "
               "when solved to optimality. What matters is the size of the gap, and whether it stays "
               "when you change the assumptions. 'cost_with_real_outcomes' and 'real_failures' use the true labels, "
               "which the scheduler never sees.")
