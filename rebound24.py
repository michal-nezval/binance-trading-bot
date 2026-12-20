"""Frozen L2 seed and walk-forward comparison for the rebound-only observer."""
import hashlib
import json
import math
from collections import Counter

from contest24 import Contest, METHODS
from contest24_review import DEST, SESSIONS, batch, errors, ledger, lower_priority, verify_archive
from learner24 import DAY, MIN_TRAIN, dump
from market import stamp
from paper24 import DB
from report import atomic, save_csv

SEED = DB.with_name("rebound24-v1.json")
DIGEST = "4e72e270b06f2db6df8749184dd550e4f21d18c46efa74977f38888f1870c1cf"
KINDS = ("bounce", "pressure")
MARKETS = ("ADA", "DOGE", "LINK")
DAYS = 730
HALF_LIFE = 180
GROUPS = ("short", "long", "focus")


def load_seed(path=SEED):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unexpected rebound24 seed. Check the L2 replay and version.")
    return json.loads(raw)


def labels(rows):
    return [(int(r["closed"]), json.loads(r["features"]), float(r["pnl"]) / float(r["cost"]))
            for r in rows if r["status"] == "done"]


def extended(examples, day):
    return Contest(examples, day, days=DAYS, half_life=HALF_LIFE)


def walk(batches):
    history, focus = [], []
    previous = 0
    for date, rows in batches:
        day = stamp(date)
        if day <= previous:
            raise ValueError("Dates must increase")
        previous = day
        history = [x for x in history if x[0] >= day - DAYS * DAY]
        focus = [x for x in focus if x[0] >= day - DAYS * DAY]
        recent = [x for x in history if x[0] >= day - 90 * DAY]
        events = [r for r in rows if r["kind"] in KINDS]
        if min(len(recent), len(focus)) >= MIN_TRAIN:
            models = (Contest(recent, day), extended(history, day), extended(focus, day))
            entries = []
            for r in events:
                x = json.loads(r["features"])
                pred = {"base": bool(int(r["allowed"])), "mean": models[-1].mean}
                for group, model in zip(GROUPS, models, strict=True):
                    pred.update({group + "_" + k: v for k, v in model.scores(x).items()})
                entries.append((r, pred))
            yield date, [m.n for m in models], entries
        history.extend(labels(rows))
        focus.extend(labels(events))


def review(batches):
    keys = [g + "_" + k for g in GROUPS for k in METHODS]
    audit, sessions, entries = [], [], []
    for date, sizes, forecasts in walk(batches):
        sessions.append([date, *sizes, len(forecasts), sum(r["status"] == "done" for r,p in forecasts)])
        entries.extend(forecasts)
        for r, pred in forecasts:
            audit.append([date, r["id"], r["asset"], r["decision"], r["kind"], int(pred["base"]),
                          *(pred[k] for k in keys), pred["mean"], r["status"], r["closed"], r["cost"], r["pnl"]])
    results = []
    for key in ["base", *keys, "mean"]:
        if key == "mean":
            result = dict(arm=key)
        else:
            trades, result = ledger(entries, key)
            daily = Counter()
            for trade in trades:
                daily[trade[3] // DAY] += trade[-1]
            result["days"] = len(daily)
            result["withoutBest"] = result["net"] - max(daily.values(), default=0.)
        if key != "base":
            n, sse = errors(entries, key)
            result["rmse"] = 100 * math.sqrt(sse/n)
        results.append(result)
    counts = Counter(r["status"] for r,p in entries)
    return dict(sessions=sessions, counts=counts, results=results), keys, audit


def main():
    lower_priority()
    batches = [(d, batch(d)) for d in SESSIONS]
    verify_archive(batches)
    events = [r for d, rows in batches for r in rows if r["kind"] in KINDS]
    if set(r["asset"] for r in events) != set(MARKETS):
        raise ValueError("Unexpected L2 markets")
    seed = dump(labels(events))
    checksum = hashlib.sha256(seed.encode()).hexdigest()
    if checksum != DIGEST:
        raise ValueError("Check seed before publishing: " + checksum)
    data, keys, audit = review(batches)
    data.update(seed=len(labels(events)), dates=len(batches))
    save_csv(DEST/"rebound_history.csv",
             "day id asset decision kind base " + " ".join(keys) + " mean status closed cost pnl", audit)
    save_csv(DEST/"rebound_days.csv", "day short long focus events completed", data["sessions"])
    template = DB.parent.parent / "rebound24.html"
    atomic(DEST/"rebound_history.html", template.read_text(encoding="utf-8").replace("__DATA__",dump(data)))
    atomic(SEED, seed)
    print(dump(data))


if __name__ == "__main__":
    main()
