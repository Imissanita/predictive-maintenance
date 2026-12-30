"""Steps 2 and 3: predict machine failure and compare two models.

Run:  python src/train_model.py

How a fair test is kept:
* Only the readings table is used. The failure reasons are never loaded.
* 20% of the rows are locked away as a test set.
* The better model and the alert threshold are chosen with cross-validation
  on the other 80%. The test set is used once, for the final scores.
"""
import json

import joblib
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss,
                             confusion_matrix, f1_score,
                             precision_recall_curve, precision_score,
                             recall_score)
from sklearn.model_selection import (StratifiedKFold, cross_val_predict,
                                     train_test_split)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from db import ROOT, connect

SEED = 42
RAW = ["air_temp_k", "process_temp_k", "speed_rpm", "torque_nm", "tool_wear_min"]
NUMERIC = RAW + ["temp_gap_k", "power_w"]
FEATURES = ["machine_type"] + NUMERIC
TARGET = "machine_failure"


def add_features(df):
    """Add two simple physical quantities made from the sensor readings."""
    df = df.copy()
    df[RAW] = df[RAW].astype(float)
    df["temp_gap_k"] = df["process_temp_k"] - df["air_temp_k"]
    # mechanical power = torque x angular speed (radians per second)
    df["power_w"] = df["torque_nm"] * df["speed_rpm"] * 2 * 3.141592653589793 / 60
    return df


def get_readings(conn):
    cols = ["udi", "machine_type", *RAW, TARGET]
    with conn.cursor() as cur:
        cur.execute(f"SELECT {', '.join(cols)} FROM readings ORDER BY udi")
        return add_features(pd.DataFrame(cur.fetchall(), columns=cols))


def make_models():
    """class_weight makes the rare failures count more during training.

    That also pushes the predicted risks too high. The scheduler needs
    honest probabilities, so CalibratedClassifierCV corrects them.
    """
    def prepare():
        return ColumnTransformer([
            ("type", OneHotEncoder(categories=[["L", "M", "H"]]), ["machine_type"]),
            ("numbers", StandardScaler(), NUMERIC)])

    logistic = make_pipeline(prepare(), LogisticRegression(
        class_weight="balanced", max_iter=2000))
    forest = make_pipeline(prepare(), RandomForestClassifier(
        n_estimators=200, min_samples_leaf=3, class_weight="balanced_subsample",
        random_state=SEED, n_jobs=-1))
    return {name: CalibratedClassifierCV(m, method="sigmoid", cv=5)
            for name, m in (("Logistic regression", logistic),
                            ("Random forest", forest))}


def best_f1_threshold(y, risk):
    """Risk level above which we raise an alert, chosen to maximise F1."""
    precision, recall, thresholds = precision_recall_curve(y, risk)
    f1 = 2 * precision * recall / (precision + recall + 1e-12)
    return float(thresholds[f1[:-1].argmax()])


def score(y, risk, threshold):
    alert = risk >= threshold
    tn, fp, fn, tp = confusion_matrix(y, alert, labels=[0, 1]).ravel()
    return {
        "precision": precision_score(y, alert, zero_division=0),
        "recall": recall_score(y, alert, zero_division=0),
        "f1": f1_score(y, alert, zero_division=0),
        "pr_auc": average_precision_score(y, risk),
        "brier": brier_score_loss(y, risk),
        "true_alerts": int(tp), "false_alerts": int(fp),
        "missed_failures": int(fn), "correct_no_alert": int(tn),
    }


def train(df):
    """Return (metrics, best model, test-set predictions)."""
    if df[TARGET].sum() < 50:
        raise ValueError("Fewer than 50 failures: too few to train and test fairly.")
    train_df, test_df = train_test_split(
        df, test_size=0.2, stratify=df[TARGET], random_state=SEED)
    folds = StratifiedKFold(5, shuffle=True, random_state=SEED)

    metrics = {"train_rows": len(train_df), "test_rows": len(test_df),
               "test_failures": int(test_df[TARGET].sum()),
               # PR-AUC that random guessing would get
               "pr_auc_of_guessing": float(test_df[TARGET].mean()), "models": {}}
    fitted, test_risk = {}, {}
    for name, model in make_models().items():
        print(f"Training {name} ...", flush=True)
        cv_risk = cross_val_predict(model, train_df[FEATURES], train_df[TARGET],
                                    cv=folds, method="predict_proba")[:, 1]
        threshold = best_f1_threshold(train_df[TARGET], cv_risk)
        fitted[name] = model.fit(train_df[FEATURES], train_df[TARGET])
        test_risk[name] = model.predict_proba(test_df[FEATURES])[:, 1]
        metrics["models"][name] = {
            "cv_pr_auc": float(average_precision_score(train_df[TARGET], cv_risk)),
            "threshold": threshold,
            **{k: (v if isinstance(v, int) else float(v)) for k, v in
               score(test_df[TARGET], test_risk[name], threshold).items()}}

    best = max(metrics["models"], key=lambda n: metrics["models"][n]["cv_pr_auc"])
    metrics["best_model"] = best
    predictions = test_df[["udi", "machine_type", *RAW, TARGET]].copy()
    predictions["risk"] = test_risk[best]
    predictions["alert"] = (test_risk[best] >= metrics["models"][best]["threshold"]).astype(int)
    return metrics, fitted[best], predictions


def main():
    conn = connect()
    df = get_readings(conn)
    conn.close()
    metrics, model, predictions = train(df)
    (ROOT / "output").mkdir(exist_ok=True)
    (ROOT / "models").mkdir(exist_ok=True)
    (ROOT / "output" / "metrics.json").write_text(json.dumps(metrics, indent=2))
    predictions.to_csv(ROOT / "output" / "test_predictions.csv", index=False)
    joblib.dump(model, ROOT / "models" / "best_model.joblib")
    table = pd.DataFrame(metrics["models"]).T
    print(table[["precision", "recall", "f1", "pr_auc"]].astype(float).round(3))
    print(f"PR-AUC of random guessing: {metrics['pr_auc_of_guessing']:.3f}")
    print("Chosen by cross-validation:", metrics["best_model"])


if __name__ == "__main__":
    main()
