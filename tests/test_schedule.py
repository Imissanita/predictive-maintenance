"""Steps 4 and 5 tests, on small made-up examples."""
import copy
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from schedule import (check_assumptions, compare, evaluate, first_come_first_served,
                      load_assumptions, optimize)


def machines(rows):
    df = pd.DataFrame(rows, columns=["machine_type", "risk"])
    return df.assign(udi=range(1, len(df) + 1), machine_failure=0, alert=(df.risk > .3).astype(int))


SMALL = {
    "service_success": 1.0,
    "technicians": [{"name": "A", "hourly_rate": 10, "skill_L": True, "skill_M": False, "skill_H": False, "max_shifts": 1}],
    "shifts": [{"name": "Day", "hours": 2, "pay_multiplier": 1.0}, {"name": "Night", "hours": 2, "pay_multiplier": 2.0}],
    "machine_types": [{"machine_type": t, "service_hours": 2, "failure_cost": 1000} for t in "LMH"]}


def test_hand_calculation():
    # One 2-hour job fits. The best choice is the 0.8 machine in the day shift.
    m = machines([("L", .1), ("L", .8), ("M", .9)])
    jobs, status = optimize(m, SMALL)
    assert status == "Optimal" and jobs == [(1, 0, 0)]
    e = evaluate(m, jobs, SMALL)
    assert e["labor_cost"] == 20                                  # 2 h x 10
    assert e["expected_failure_cost"] == pytest.approx(1000)      # 100 + 0 + 900
    # if only machine 3 really failed: 20 labor + 1000
    real = evaluate(m.assign(machine_failure=[0, 0, 1]), jobs, SMALL)
    assert real["cost_with_real_outcomes"] == pytest.approx(1020)
    fcfs = first_come_first_served(m, SMALL)
    assert fcfs == [(0, 0, 0)]                                    # takes the first request
    assert evaluate(m, fcfs, SMALL)["total_expected_cost"] == pytest.approx(1720)
    # Night costs 40 labor, and half of the 0.8 risk happens while waiting.
    assert evaluate(m, [(1, 0, 1)], SMALL)["total_expected_cost"] == pytest.approx(100 + 900 + 400 + 40)


def test_low_risk_machine_is_left_alone():
    assert optimize(machines([("L", .001)]), SMALL)[0] == []


def test_matches_trying_every_schedule():
    """Compare PuLP with brute force on random small problems."""
    a = copy.deepcopy(SMALL)
    a["service_success"] = .8
    a["technicians"].append({"name": "B", "hourly_rate": 15, "skill_L": True, "skill_M": True, "skill_H": True, "max_shifts": 2})
    g = np.random.default_rng(1)
    for _ in range(5):
        m = machines(list(zip(g.choice(list("LMH"), 4), g.random(4) * .3)))
        best = float("inf")
        for combo in itertools.product([None, (0, 0), (0, 1), (1, 0), (1, 1)], repeat=4):
            jobs = [(i, *x) for i, x in enumerate(combo) if x]
            slots = [x for x in combo if x]
            if (len(set(slots)) == len(slots) and not {(0, 0), (0, 1)} <= set(slots)
                    and all(t == 1 or m.machine_type[i] == "L" for i, t, _ in jobs)):
                best = min(best, evaluate(m, jobs, a)["total_expected_cost"])
        assert evaluate(m, optimize(m, a)[0], a)["total_expected_cost"] == pytest.approx(best)


@pytest.mark.parametrize("seed", range(3))
def test_all_schedules_respect_the_limits(seed):
    a, g = load_assumptions(), np.random.default_rng(seed)
    m = machines(list(zip(g.choice(list("LMH"), 60), g.random(60) ** 3)))
    table, best, _ = compare(m, a)
    hours = {t["machine_type"]: t["service_hours"] for t in a["machine_types"]}
    for jobs in (best, first_come_first_served(m, a), first_come_first_served(m, a, True)):
        assert len({i for i, _, _ in jobs}) == len(jobs)
        used, worked = {}, {}
        for i, t, s in jobs:
            assert a["technicians"][t][f"skill_{m.machine_type[i]}"]
            used[t, s] = used.get((t, s), 0) + hours[m.machine_type[i]]
            worked.setdefault(t, set()).add(s)
        assert all(h <= a["shifts"][s]["hours"] for (_, s), h in used.items())
        assert all(len(s) <= a["technicians"][t]["max_shifts"] for t, s in worked.items())
    assert table.total_expected_cost.idxmin() == "Optimized"


@pytest.mark.parametrize("change", [
    lambda a: a["technicians"].clear(),
    lambda a: a["shifts"][0].update(hours=-1),
    lambda a: a["technicians"][1].update(name=a["technicians"][0]["name"]),
    lambda a: a["technicians"][0].update(hourly_rate=float("nan")),
])
def test_bad_assumptions_are_refused(change):
    a = load_assumptions()
    change(a)
    with pytest.raises(ValueError):
        check_assumptions(a)
