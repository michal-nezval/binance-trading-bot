"""Offline monthly walk-forward comparison on minute setups, not portfolio returns."""
import csv
import math
import numpy as np

from market import stamp
from mass24_minutes import CACHE, COLUMNS, START, lower_priority
from regime26 import OUT
from report import save_csv
from spot_archive import DAY, months, following

WINDOW = 12
END = "2026-11"  # Exclusive. Do not select on the incoming November/December L2 sample.
MODELS = ("mean", "minute", "minute_btc")


def load_context():
    with (OUT / "context.csv").open(encoding="utf-8") as file:
        return {stamp(r["day_utc"]): [float(r["close_vs_sma200"]), float(r["sma50_vs_sma200"]),
                                      float(r["daily_log_vol30"]), int(r["phase"] == "bull"),
                                      int(r["phase"] == "bear")]
                for r in csv.DictReader(file) if r["phase"] != "unknown" and r["daily_log_vol30"]}


def sample(month, states, disputed):
    with np.load(CACHE / (month + ".npz"), allow_pickle=False) as archive:
        if tuple(archive["columns"]) != COLUMNS:
            raise ValueError("Unexpected minute schema")
        rows = archive["rows"]
    start, stop = stamp(month + "-01"), stamp(following(month) + "-01")
    rows = rows[rows[:, 3] > 0]  # Only filled setups have observed returns.
    if (not np.isfinite(rows).all() or np.any(rows[:, 0] < start)
            or np.any(rows[:, 2] <= rows[:, 0]) or np.any(rows[:, 2] >= stop)):
        raise ValueError("Invalid observations or outcomes crossing month boundary")
    days = rows[:, 0].astype(np.int64) // DAY * DAY
    valid = np.array([d in states and d not in disputed for d in days], dtype=bool)
    if not valid.any():
        raise ValueError("No complete examples for " + month)
    context = np.array([states[d] for d in days[valid]])
    r = rows[valid]
    return np.column_stack((r[:, 4] / r[:, 3] * 10000, r[:, 6:], context))


def ridge(x, y, test):
    # All transformations and the intercept are fitted on the previous months only.
    center, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale < 1e-10] = 1.
    z = (x - center) / scale
    beta = np.linalg.solve(z.T @ z + np.eye(z.shape[1]) * (.01 * len(y)), z.T @ (y - y.mean()))
    return y.mean() + ((test - center) / scale) @ beta


def predict(train, future_features):
    y, x = train[:, 0], train[:, 1:]
    n = len(COLUMNS) - 6
    return (np.full(len(future_features), y.mean()),
            ridge(x[:, :n], y, future_features[:, :n]), ridge(x, y, future_features))


def metrics(period, model, pred, actual):
    positive = pred > 0
    return [period, model, len(pred), round(math.sqrt(np.mean((pred - actual)**2)), 4),
            round(pred.mean(), 4), round(actual.mean(), 4), int(positive.sum()),
            round(pred[positive].mean(), 4) if positive.any() else None,
            round(actual[positive].mean(), 4) if positive.any() else None]


def main():
    states = load_context()
    with open("reports/flow25/lead/differences.csv", encoding="utf-8") as file:
        disputed = {stamp(r["time_utc"][:10]) for r in csv.DictReader(file)}
    history, scores, records = [], [], []
    for month in months(START, END):
        test = sample(month, states, disputed)
        if len(history) == WINDOW:
            forecasts = predict(np.vstack(history), test[:, 1:])
            scores.append(np.column_stack((test[:, 0], *forecasts)))
            for name, pred in zip(MODELS, forecasts):
                records.append(metrics(month, name, pred, test[:, 0]))
            history.pop(0)
        history.append(test)
    result = np.vstack(scores)
    for i, name in enumerate(MODELS, 1):
        records.append(metrics("all", name, result[:, i], result[:, 0]))
    save_csv(OUT / "contest.csv", "month model setups rmse_bps predicted_bps actual_bps "
             "positive_count positive_predicted_bps positive_actual_bps", records)


if __name__ == "__main__":
    lower_priority()
    main()
