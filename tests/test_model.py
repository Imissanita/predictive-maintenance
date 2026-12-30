"""Steps 2 and 3 tests, on simulated data."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from load_data import MODE_COLS, read_and_check
from simulated_data import simulate
from train_model import FEATURES, TARGET, add_features, best_f1_threshold, score, train


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    path = tmp_path_factory.mktemp("d") / "simulated.csv"
    simulate().to_csv(path, index=False)
    return add_features(read_and_check(path))


def test_failure_reasons_are_not_inputs():
    assert not set(FEATURES) & ({TARGET, "udi", "product_id"} | set(MODE_COLS.values()))


def test_scores_match_hand_calculation():
    # alerts: rows 1, 2, 3. Real failures: rows 1, 2, 5.
    s = score(np.array([1, 1, 0, 0, 1]), np.array([.9, .8, .7, .2, .1]), .5)
    assert s["precision"] == pytest.approx(2 / 3) and s["recall"] == pytest.approx(2 / 3)
    assert (s["true_alerts"], s["false_alerts"], s["missed_failures"]) == (2, 1, 1)


def test_threshold_separates_clear_cases():
    assert best_f1_threshold([0, 0, 1, 1], np.array([.1, .2, .8, .9])) == pytest.approx(.8)


def test_training(data):
    metrics, model, predictions = train(data)
    assert set(metrics["models"]) == {"Logistic regression", "Random forest"}
    assert metrics["train_rows"] + metrics["test_rows"] == len(data)
    assert len(predictions) == metrics["test_rows"]
    assert predictions.risk.between(0, 1).all()
    best = metrics["models"][metrics["best_model"]]
    assert best["pr_auc"] > 3 * metrics["pr_auc_of_guessing"]
    # calibrated: average predicted risk is near the real failure rate
    assert predictions.risk.mean() == pytest.approx(data[TARGET].mean(), abs=.02)


def test_too_few_failures_is_refused(data):
    with pytest.raises(ValueError, match="Fewer than 50"):
        train(data[data[TARGET] == 0])
