"""Reconcile prediction errors and long-only virtual fills for models26."""
import csv
import math
import numpy as np

from models26 import DEST, FIRST, CHECK, END, NAMES, WINDOWS, load_context, months, stamp, DAY
from report import save_csv
from spot_archive import read_month, ASSETS
from ws_paper import BUY, SELL, CAPITAL, LIMIT, MIN


def replay(rows, pred):
    """Trade only positive forecasts. Original delays, single position and turnover caps."""
    cash = peak = CAPITAL
    ready = drawdown = count = 0
    last_day = None
    ledger = []
    for (signal, asset, close, cost, net, _), score in zip(rows, pred, strict=True):
        if score <= 0 or signal < ready:
            continue
        day = int(signal) // DAY
        if day != last_day:
            count, last_day = 0, day
        if count == 3:
            continue
        # A failed attempt still occupies the next minute. Do not select by future fill.
        ready = signal + 2 * MIN
        spend = min(cost, cash * LIMIT)
        if spend < 10 * BUY:
            continue
        pnl = spend * net / cost
        cash += pnl
        peak = max(peak, cash)
        drawdown = max(drawdown, 100*(1-cash/peak))
        ready = close + 30 * MIN
        count += 1
        ledger.append([int(signal), ASSETS[int(asset)], int(close), score, spend, pnl, cash])
    return ledger, drawdown


def summarize(period, name, w, rows, pred, extreme, specialist):
    filled = rows[:, 3] > 0
    actual = 10000 * rows[filled, 4] / rows[filled, 3]
    forecast = pred[filled]
    sq = (forecast - actual)**2
    positive = forecast > 0
    trades, dd = replay(rows, pred)
    net = math.fsum(t[-2] for t in trades)
    stats = [period, name, w, len(actual), specialist, np.sqrt(sq.mean()),
             np.sqrt(sq[extreme[filled]].mean()) if extreme[filled].any() else None,
             int(positive.sum()), actual[positive].mean() if positive.any() else None,
             len(trades), sum(t[-2] > 0 for t in trades), net, 100*net/CAPITAL, dd]
    return stats, trades


def review(first, end, period, variants, counts, states):
    rows, high, metrics, ledger = [], [], [], []
    forecasts = {v: [] for v in variants}
    specialist = dict.fromkeys(variants, 0)
    for month in months(first, end):
        cut = stamp(month+"-01")
        # Use the trailing year of daily volatility, never the distribution in the test month.
        threshold = np.quantile([s[2] for d, s in states.items() if cut-365*DAY <= d < cut], .9)
        with np.load(DEST/(month+".npz"), allow_pickle=False) as data:
            execution = data["execution"]
            rows.append(execution)
            high.append(data["vol"] > threshold)
            for name, w in variants:
                pred = data[f"{name}_{w}"]
                if len(pred) != len(execution) or not np.isfinite(pred).all():
                    raise ValueError("Invalid prediction")
                forecasts[name, w].append(pred)
                specialist[name, w] += counts[month, name, w]
    rows, high = np.vstack(rows), np.concatenate(high)
    if np.any(np.diff(rows[:, 0]) < 0):
        raise ValueError("Unsorted execution log")
    for name, w in variants:
        score, orders = summarize(period, name, w, rows, np.concatenate(forecasts[name,w]),
                                  high, specialist[name,w])
        metrics.append(score)
        ledger.extend([[period, name, w, *t] for t in orders])
    return metrics, ledger


def main():
    states = load_context()
    with (DEST/"selection.csv").open(encoding="utf-8") as f:
        chosen = [(r["model"], int(r["days"])) for r in csv.DictReader(f)]
    with (DEST/"monthly.csv").open(encoding="utf-8") as f:
        counts = {(r["month"], r["model"], int(r["days"])): int(r["specialist"])
                  for r in csv.DictReader(f)}
    full = [(k,w) for k in NAMES for w in WINDOWS]
    summaries, trades, benchmarks = [], [], []
    for start, stop, label, variants in [(FIRST,CHECK,"dev",full), (CHECK,END,"check",chosen)]:
        scores, orders = review(start, stop, label, variants, counts, states)
        summaries.extend(scores)
        trades.extend(orders)
        dates = list(months(start, stop))
        btc = read_month("BTC", dates[-1])[-1].close * SELL / (read_month("BTC", start)[0].open * BUY) - 1
        benchmarks.append([label, dates[0], dates[-1], 0, 100*btc])
        print(label, "BTC", round(100*btc, 3), "best RMSE", min(scores, key=lambda x:x[5])[:6])
    save_csv(DEST/"benchmarks.csv", "period first_month last_month cash_pct btc_pct", benchmarks)
    save_csv(DEST/"summary.csv", "period model days filled specialist rmse_bps high_vol_rmse_bps "
             "positive positive_actual_bps trades wins net_usdt return_pct closed_drawdown_pct", summaries)
    save_csv(DEST/"trades.csv", "period model days signal_ms asset close_ms predicted_bps cost net cash", trades)


if __name__ == "__main__":
    main()
