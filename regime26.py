"""Offline BTC context for the original minute replays. No change to paper accounts."""
import csv
import math
import statistics
from pathlib import Path

from market import STEP, stamp, utc
from report import save_csv
from spot_archive import DAY, months, read_month
from ws_minutes import FIRST, LAST, OUT as MINUTES

OUT = Path("reports/regime26")
# UTC dates of blocks 630000 and 840000. Use only after the block day has closed.
# https://www.blockchain.com/explorer/blocks/btc/630000
# https://www.blockchain.com/explorer/blocks/btc/840000
HALVINGS = (stamp("2020-05-11"), stamp("2024-04-20"))


def context(day, closes):
    """Keys are UTC session starts. Only completed sessions enter the calculation."""
    if day % DAY:
        raise ValueError("Expected UTC midnight")
    history = [closes.get(day - i * DAY) for i in range(1, 211)]
    prices = [v for v in history if v is not None][:200]
    if history[0] is None or len(prices) < 200:
        return None
    if not all(0 < v < math.inf for v in prices):
        raise ValueError("Invalid BTC close")
    fast = statistics.fmean(prices[:50])
    slow = statistics.fmean(prices)
    last = prices[0]
    phase = "bull" if last > fast > slow else "bear" if last < fast < slow else "mixed"
    # Never interpret a return across a missing day as a one-day move.
    returns = [math.log(a / b) for a, b in zip(history[:30], history[1:31])
               if a is not None and b is not None]
    prior = max((t for t in HALVINGS if t < day), default=None)
    return (phase, last / slow - 1, fast / slow - 1,
            statistics.stdev(returns) if len(returns) >= 25 else None,
            (day - prior) // DAY if prior is not None else None)


def main():
    # Warm up on checked 15-minute bars. read_month excludes known exchange halts.
    closes = {}
    for month in months("2021-06", utc(LAST)[:7]):
        for bar in read_month("BTC", month):
            if (bar.t + STEP) % DAY == 0:
                closes[bar.t + STEP - DAY] = bar.close
    states = {d: context(d, closes) for d in range(FIRST, LAST, DAY)}
    with open("reports/flow25/lead/differences.csv", encoding="utf-8") as file:
        disputed = {row["time_utc"][:10] for row in csv.DictReader(file)}
    groups = {}
    with (MINUTES / "trades.csv").open(encoding="utf-8") as file:
        for row in csv.DictReader(file):
            rule, date = row["rule"], row["day_utc"]
            if rule not in ("price", "flow") or date in disputed:
                continue
            state = states[stamp(date)]
            if state is None:
                continue
            groups.setdefault((rule, state[0]), []).append(row)
    summary = []
    for (rule, phase), trades in sorted(groups.items()):
        net = [float(r["net_usdt"]) for r in trades]
        gross = [float(r["gross_usdt"]) for r in trades]
        bps = [10000 * v / float(r["cost"]) for v, r in zip(net, trades)]
        summary.append([rule, phase, len({r["day_utc"] for r in trades}), len(trades),
                        sum(v > 0 for v in net), round(sum(gross), 2), round(sum(net), 2),
                        round(statistics.fmean(bps), 2)])
    OUT.mkdir(parents=True, exist_ok=True)
    save_csv(OUT / "context.csv",
             "day_utc phase close_vs_sma200 sma50_vs_sma200 daily_log_vol30 days_since_halving",
             ([utc(d)[:10], *(s or ("unknown", None, None, None, None))] for d, s in states.items()))
    save_csv(OUT / "summary.csv",
             "rule phase traded_days trades wins gross_usdt net_usdt mean_net_bps", summary)


if __name__ == "__main__":
    main()
