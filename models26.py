"""Offline monthly walk-forward models. Uses local minute examples, never live accounts."""
import csv
import os
from pathlib import Path
from time import perf_counter

for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ.setdefault(key, "2")
os.environ.setdefault("MPLCONFIGDIR", str(Path("data/mpl26").resolve()))

import numpy as np

from contest26 import CACHE, COLUMNS, START, END, OUT, load_context, ridge
from market import stamp
from regime25_archive import lower_priority
from report import save_csv
from spot_archive import DAY, following, months

DEST = OUT / "models"
FIRST, CHECK = "2023-01", "2026-07"
WINDOWS = (30, 60, 90, 180, 270, 365)
TREES = ("catboost", "lightgbm", "xgboost")
SEED = 2609
THREADS = 2
ROUNDS = 40
MIN_ROWS, MIN_DAYS = 500, 14
NAMES = ("mean", "ridge") + tuple(k + s for k in TREES for s in ("", "_phase"))


def examples(month, states, excluded):
    with np.load(CACHE / (month + ".npz"), allow_pickle=False) as f:
        if tuple(f["columns"]) != COLUMNS:
            raise ValueError("Unexpected columns")
        r = f["rows"]
    start, stop = stamp(month+"-01"), stamp(following(month)+"-01")
    filled = r[:, 3] > 0
    if (not np.isfinite(r).all() or np.any(r[:, 0] < start) or np.any(r[:, 0] >= stop)
            or np.any(np.diff(r[:, 0]) < 0) or np.any(r[:, 3] < 0)
            or np.any(r[filled, 2] <= r[filled, 0]) or np.any(r[filled, 2] >= stop)
            or np.any(r[~filled, 2:5] != 0)):
        raise ValueError("Invalid cached examples for "+month)
    days = r[:, 0].astype(np.int64) // DAY * DAY
    keep = np.array([d in states and d not in excluded for d in days])
    if not keep.any():
        raise ValueError("No complete examples for "+month)
    # Keep unsuccessful fill attempts for the portfolio. No execution fields in X.
    return np.column_stack((r[keep], [states[d] for d in days[keep]]))


def training(history, cutoff, days):
    t = history[:, 0]
    keep = (t >= cutoff-days*DAY) & (t < cutoff) & (history[:, 3] > 0)
    keep &= (history[:, 2] < cutoff) & (history[:, 2] > t)
    return history[keep]


def target(rows):
    return 10000 * rows[:, 4] / rows[:, 3]


def tree(name, x, y, future, timings=None):
    start = perf_counter()
    def finish(predict):
        trained = perf_counter()
        result = predict()
        if timings is not None:
            timings.append([(trained-start)*1000, (perf_counter()-trained)*1000])
        return result

    if name == "catboost":
        from catboost import CatBoostRegressor
        model = CatBoostRegressor(iterations=ROUNDS, depth=4, learning_rate=.06,
                                  random_seed=SEED, thread_count=THREADS, verbose=False,
                                  allow_writing_files=False, border_count=63)
        model.fit(x, y)
        return finish(lambda: model.predict(future, thread_count=THREADS))
    if name == "lightgbm":
        import lightgbm as gb
        data = gb.Dataset(x, label=y)
        model = gb.train(dict(objective="regression", max_depth=4, num_leaves=16,
                              learning_rate=.06, num_threads=THREADS, seed=SEED,
                              max_bin=63, deterministic=True, force_col_wise=True, verbosity=-1),
                         data, num_boost_round=ROUNDS)
        return finish(lambda: model.predict(future, num_threads=THREADS))
    if name == "xgboost":
        import xgboost as xgb
        model = xgb.train(dict(objective="reg:squarederror", tree_method="hist", max_depth=4,
                               eta=.06, nthread=THREADS, seed=SEED, max_bin=63),
                          xgb.DMatrix(x, label=y, nthread=THREADS), num_boost_round=ROUNDS)
        return finish(lambda: model.inplace_predict(future))
    raise ValueError(name)


def phase(x):
    # Last two columns are yesterday's bull/bear flags. Zero means mixed.
    return (x[:, -2] - x[:, -1]).astype(int)


def specialize(name, x, y, day, future, shared, fit=tree):
    result = shared.copy()
    used = np.zeros(len(future), dtype=bool)
    train_state, test_state = phase(x), phase(future)
    for state in np.unique(test_state):
        source, dest = train_state == state, test_state == state
        if source.sum() < MIN_ROWS or len(np.unique(day[source])) < MIN_DAYS:
            continue
        result[dest] = fit(name, x[source], y[source], future[dest])
        used[dest] = True
    return result, used


def forecast(train, future, names):
    x = np.ascontiguousarray(train[:, 6:])
    y = target(train)
    days = train[:, 0].astype(np.int64) // DAY
    default = np.zeros(len(future), dtype=bool)
    if "mean" in names:
        yield "mean", np.full(len(future), y.mean()), default
    if "ridge" in names:
        yield "ridge", ridge(x, y, future), default
    for name in TREES:
        special = name+"_phase"
        if not {name, special}.intersection(names):
            continue
        shared = tree(name, x, y, future)
        if name in names:
            yield name, shared, default
        if special in names:
            pred, used = specialize(name, x, y, days, future, shared)
            yield special, pred, used


def inputs():
    states = load_context()
    with open("reports/flow25/lead/differences.csv", encoding="utf-8") as file:
        excluded = {stamp(r["time_utc"][:10]) for r in csv.DictReader(file)}
    return states, excluded


def benchmark():
    """Reproduce the first full-year fold and time fits and batched predictions separately."""
    states, excluded = inputs()
    past = np.vstack([examples(m, states, excluded) for m in months(START,FIRST)])
    train = training(past, stamp(FIRST+"-01"), 365)
    test = examples(FIRST, states, excluded)
    x, y = np.ascontiguousarray(train[:, 6:]), target(train)
    future = np.ascontiguousarray(test[:, 6:])
    rows = []
    with np.load(DEST/(FIRST+".npz"), allow_pickle=False) as archive:
        for name in TREES:
            times = []
            for _ in range(4):
                pred = tree(name, x, y, future, times)
                np.testing.assert_allclose(pred, archive[name+"_365"], atol=1e-5)
            rows.append([name,len(x),len(future),*np.median(times[1:],axis=0)])
    save_csv(DEST/"timings.csv","model train_rows test_rows fit_ms batch_prediction_ms",rows)


def run():
    lower_priority()
    import catboost, lightgbm, xgboost
    print(catboost.__version__, lightgbm.__version__, xgboost.__version__, flush=True)
    states, excluded = inputs()
    DEST.mkdir(parents=True, exist_ok=True)
    past, log, errors = [], [], {}
    for month in months(START, END):
        if month == CHECK:
            selected = select(errors)
            save_csv(DEST/"selection.csv", "model days dev_rmse_bps",
                     [[k, w, np.sqrt(errors[k, w][0]/errors[k, w][1])] for k, w in selected])
            print("Locked", selected, flush=True)
        test = examples(month, states, excluded)
        if month >= FIRST:
            t = perf_counter()
            check = month >= CHECK
            cutoff = stamp(month+"-01")
            history = np.vstack(past)
            features = np.ascontiguousarray(test[:, 6:])
            filled = test[:, 3] > 0
            actual = target(test[filled])
            data = {"execution":test[:, :6], "phase":phase(features), "vol":features[:, -3]}
            for w in WINDOWS:
                names = [name for name in NAMES if not check or (name, w) in selected]
                if not names:
                    continue
                train = training(history, cutoff, w)
                for name, pred, used in forecast(train, features, names):
                    if pred.shape != (len(test),) or not np.isfinite(pred).all():
                        raise ValueError("Invalid forecast")
                    data[f"{name}_{w}"] = pred
                    sse = float(np.sum((pred[filled] - actual)**2))
                    if not check:
                        totals = errors.setdefault((name, w), [0., 0])
                        totals[0] += sse
                        totals[1] += len(actual)
                    log.append([month, name, w, len(train), len(actual), int(used[filled].sum()),
                                np.sqrt(sse/len(actual)), int((pred[filled]>0).sum())])
            np.savez_compressed(DEST/(month+".npz"), **data)
            print(month, len(actual), round(perf_counter()-t, 2), flush=True)
        past.append(test)
        past = past[-13:]
    save_csv(DEST/"monthly.csv", "month model days train filled specialist rmse_bps positive", log)
    benchmark()


def select(errors):
    # One window per baseline and one configuration per tree family, before checking.
    def loss(k):
        sse, n = errors[k]
        return sse/n
    return [min(((name, w) for name in NAMES if name.split("_")[0] == family for w in WINDOWS),
                key=loss) for family in ("mean", "ridge", *TREES)]


if __name__ == "__main__":
    run()
