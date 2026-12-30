"""Steps 4 and 5: assign technicians to machines, and compare schedules.

Cost of one machine over the planning day (S shifts, numbered 0, 1, 2 ...):
* not serviced:          risk x failure_cost
* serviced in shift s:   labor
                         + risk x failure_cost x s/S            (failed while waiting)
                         + risk x failure_cost x (1 - s/S) x (1 - service_success)
All costs, skills and limits come from config/assumptions.json.
"""
import json

import pandas as pd
import pulp

from db import ROOT


def load_assumptions():
    return json.loads((ROOT / "config" / "assumptions.json").read_text(encoding="utf-8"))


def check_assumptions(a):
    if not a["technicians"] or not a["shifts"]:
        raise ValueError("Add at least one technician and one shift.")
    for key in ("technicians", "shifts"):
        names = [row["name"] for row in a[key]]
        if any(not isinstance(n, str) or not n.strip() for n in names) or len(set(names)) < len(names):
            raise ValueError(f"Every row in {key} needs its own name.")
    if not 0 <= a["service_success"] <= 1:
        raise ValueError("service_success must be between 0 and 1.")
    if {m["machine_type"] for m in a["machine_types"]} != {"L", "M", "H"}:
        raise ValueError("Machine types must be L, M and H.")
    for key, fields in (("technicians", ("hourly_rate", "max_shifts")),
                        ("shifts", ("hours", "pay_multiplier")),
                        ("machine_types", ("service_hours", "failure_cost"))):
        for row in a[key]:
            for f in fields:
                v = row.get(f)
                if v is None or v != v or v < 0:
                    raise ValueError(f"{key}: {f} must be 0 or more.")


def pick_machines(predictions, count, seed):
    """Take random test-set rows. Each row plays the role of one machine,
    and the random order plays the role of the order requests arrive in."""
    return predictions.sample(min(count, len(predictions)), random_state=seed).reset_index(drop=True)


class Costs:
    def __init__(self, a):
        check_assumptions(a)
        self.a, self.techs, self.shifts = a, a["technicians"], a["shifts"]
        self.types = {m["machine_type"]: m for m in a["machine_types"]}

    def hours(self, machine):
        return self.types[machine.machine_type]["service_hours"]

    def can_do(self, tech, machine):
        return bool(tech[f"skill_{machine.machine_type}"])

    def labor(self, machine, tech, s):
        return self.hours(machine) * tech["hourly_rate"] * self.shifts[s]["pay_multiplier"]

    def failure(self, machine, s=None):
        full = machine.risk * self.types[machine.machine_type]["failure_cost"]
        if s is None:
            return full
        waited = s / len(self.shifts)
        return full * waited + full * (1 - waited) * (1 - self.a["service_success"])


def optimize(machines, a, time_limit=60):
    """Return (jobs, solver status). A job is (machine row, tech, shift)."""
    c = Costs(a)
    rows = list(machines.itertuples())
    T, S = range(len(c.techs)), range(len(c.shifts))
    model = pulp.LpProblem("technician_schedule", pulp.LpMinimize)
    # do[m, t, s] = 1 if technician t services machine m in shift s
    do = {(m.Index, t, s): pulp.LpVariable(f"do_{m.Index}_{t}_{s}", cat="Binary")
          for m in rows for t in T for s in S if c.can_do(c.techs[t], m)}
    # on[t, s] = 1 if technician t works in shift s
    on = {(t, s): pulp.LpVariable(f"on_{t}_{s}", cat="Binary") for t in T for s in S}

    # Objective: cost change compared with leaving the machine alone
    by_index = {m.Index: m for m in rows}
    model += pulp.lpSum(
        x * (c.labor(by_index[i], c.techs[t], s)
             + c.failure(by_index[i], s) - c.failure(by_index[i]))
        for (i, t, s), x in do.items())
    for m in rows:                                   # at most one service each
        model += pulp.lpSum(x for (i, _, _), x in do.items() if i == m.Index) <= 1
    for t in T:
        for s in S:                                  # hours in the shift
            model += pulp.lpSum(x * c.hours(by_index[i]) for (i, tt, ss), x in do.items()
                                if tt == t and ss == s) <= c.shifts[s]["hours"] * on[t, s]
        model += pulp.lpSum(on[t, s] for s in S) <= c.techs[t]["max_shifts"]

    model.solve(pulp.PULP_CBC_CMD(msg=False, timeLimit=time_limit))
    status = pulp.LpStatus[model.status]
    if status == "Optimal" and model.sol_status != pulp.LpSolutionOptimal:
        status = "Time limit reached (good, but maybe not the best)"
    elif status != "Optimal":
        raise RuntimeError(f"No schedule found: {status}")
    return [key for key, x in do.items() if (x.value() or 0) > 0.5], status


def first_come_first_served(machines, a, alerts_only=False):
    """Take machines in arrival order. Give each one the earliest shift that
    has a free, qualified technician. Same rules and limits as optimize()."""
    c = Costs(a)
    used, working, jobs = {}, {t: set() for t in range(len(c.techs))}, []
    for m in machines.itertuples():
        if alerts_only and not m.alert:
            continue
        slot = next(((t, s) for s in range(len(c.shifts)) for t, tech in enumerate(c.techs)
                     if c.can_do(tech, m)
                     and (s in working[t] or len(working[t]) < tech["max_shifts"])
                     and used.get((t, s), 0) + c.hours(m) <= c.shifts[s]["hours"] + 1e-9), None)
        if slot:
            used[slot] = used.get(slot, 0) + c.hours(m)
            working[slot[0]].add(slot[1])
            jobs.append((m.Index, *slot))
    return jobs


def evaluate(machines, jobs, a):
    """Score any schedule with exactly the same cost formula.

    total_expected_cost uses the predicted risk. cost_with_real_outcomes uses the
    true label (1 = failed, 0 = did not) instead, as a check on the predictions."""
    c = Costs(a)
    plan = {i: (t, s) for i, t, s in jobs}
    labor = failure = real = 0.0
    caught = 0
    for m in machines.itertuples():
        if m.Index in plan:
            t, s = plan[m.Index]
            labor += c.labor(m, c.techs[t], s)
            failure += c.failure(m, s)
            real += c.failure(m._replace(risk=m.machine_failure), s)
            caught += m.machine_failure
        else:
            failure += c.failure(m)
            real += c.failure(m._replace(risk=m.machine_failure))
    return {"machines_serviced": len(plan), "labor_cost": labor,
            "expected_failure_cost": failure, "total_expected_cost": labor + failure,
            "cost_with_real_outcomes": labor + real,
            "real_failures_serviced": int(caught),
            "real_failures_in_group": int(machines.machine_failure.sum())}


def jobs_table(machines, jobs, a):
    c = Costs(a)
    rows = [{"shift_no": s, "Shift": c.shifts[s]["name"], "Technician": c.techs[t]["name"],
             "Machine (UDI)": int(machines.udi[i]), "Type": machines.machine_type[i],
             "Predicted risk": float(machines.risk[i]),
             "Hours": c.types[machines.machine_type[i]]["service_hours"]} for i, t, s in jobs]
    if not rows:
        return pd.DataFrame(columns=["Shift", "Technician", "Machine (UDI)", "Type", "Predicted risk", "Hours"])
    return (pd.DataFrame(rows).sort_values(["shift_no", "Technician", "Predicted risk"],
                                           ascending=[True, True, False])
            .drop(columns="shift_no").reset_index(drop=True))


def compare(machines, a):
    """Return (comparison table, optimized jobs, solver status)."""
    best, status = optimize(machines, a)
    plans = {"Optimized": best,
             "FCFS, all": first_come_first_served(machines, a),
             "FCFS, alerts only": first_come_first_served(machines, a, True),
             "No maintenance": []}
    table = pd.DataFrame({name: evaluate(machines, jobs, a) for name, jobs in plans.items()}).T
    table.index.name = "schedule"
    return table, best, status
