"""Standalone Czech report. The HTML never contacts an external service."""
import csv
import io
import json
import os
import time
from pathlib import Path
from tempfile import NamedTemporaryFile

from engine import CAPITAL, FAST, VERSION
from market import STEP, utc


def atomic(path, content):
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False,
                            newline="") as out:
        out.write(content)
    try:
        # A Windows reader can briefly block replacement of an open report.
        for attempt in range(5):
            try:
                os.replace(out.name, path)
                break
            except PermissionError:
                if attempt==4:
                    raise
                time.sleep(.05*2**attempt)
    finally:
        Path(out.name).unlink(missing_ok=True)


def save_csv(path, header, rows):
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(header.split())
    writer.writerows(rows)
    atomic(path, stream.getvalue())


def stats(name, result):
    wins = sum(t.pnl > 0 for t in result.closed)
    return [name, result.gain if result.points else 0, result.drawdown if result.points else 0,
            len(result.closed), wins, sum(t.fee for t in result.account.trades)]


def hold_stats(result):
    peak, value, dd = CAPITAL, CAPITAL, 0
    for p in result.points:
        value = p.hold
        peak = max(peak, value)
        dd = max(dd, 1 - value / peak)
    return ["Držení BTC", value / CAPITAL - 1, dd, None, None, None]


def monthly(points):
    ends = {}
    for point in points:
        ends[utc(point.t)[:7]] = point
    equity = hold = CAPITAL
    for year, p in ends.items():
        yield [year, p.equity / equity - 1, p.hold / hold - 1, p.equity]
        equity, hold = p.equity, p.hold


def trade_rows(a):
    return [[utc(x.t), x.side, round(x.price, 4), round(x.qty, 10), round(x.fee, 4),
             None if x.pnl is None else round(x.pnl, 4), x.reason, x.model] for x in a.trades]


def breakdown(name, account):
    """Reconstruct gross P&L on the exact matched quantities of closed trades."""
    completed = account.trades[:len(account.trades) // 2 * 2]
    slip = account.costs.slip
    fees = sum(t.fee for t in completed)
    slippage = sum(t.qty * t.price * slip / (1 + slip if t.side == "BUY" else 1 - slip)
                   for t in completed)
    net = sum(t.pnl for t in completed if t.pnl is not None)
    return [name, net + fees + slippage, fees, slippage, net]


def publish(mode, result, controls, start, end, bars, level=None, folder=Path("reports/day")):
    folder.mkdir(parents=True, exist_ok=True)
    a = result.account
    points = result.points
    last = bars[-1]
    trades = trade_rows(a)
    fast = trade_rows(controls[FAST].account)
    selections = [[utc(q)[:10], model, *scores.values()]
                  for q, (model, scores) in result.selections.items()]
    rows = [stats("Bot", result)] + [stats(k, v) for k, v in controls.items()] + [hold_stats(result)]
    header = "bar_utc side price_usdt qty_btc fee_usdt pnl_usdt reason model"
    save_csv(folder / f"{mode}-trades.csv", header, trades)
    save_csv(folder / f"{mode}-waves.csv", header, fast)
    save_csv(folder / f"{mode}-equity.csv", "bar_utc btc_usdt equity_usdt hold_usdt drawdown",
             ([utc(p.t), p.price, p.equity, p.hold, p.drawdown] for p in points))
    save_csv(folder / f"{mode}-training.csv", "month_utc chosen correction bounce selloff",
             selections)
    save_csv(folder / f"{mode}-comparison.csv", "strategy return drawdown closed wins fees_usdt", rows)
    data = dict(mode=mode, start=utc(start), end=utc(end), now=end, version=VERSION,
                price=last.close, capital=CAPITAL, cash=a.cash, qty=a.qty, stop=a.stop,
                model=a.model or selections[-1][1], equity=a.value(last.close),
                trades=trades[::-1], selections=selections[::-1], rows=rows, months=list(monthly(points)),
                drop=level.drop if level else None, threshold=level.threshold if level else None,
                target=a.target, deadline=utc(a.deadline) if a.qty else None, next=utc(last.t + STEP),
                entries=a.entries, resume=utc(a.resume) if a.resume > last.t else None,
                fast=fast[::-1], rebound=level.rebound if level else None,
                costs=[breakdown("Bot", a), breakdown(FAST, controls[FAST].account)],
                market=[[b.t, b.close] for b in bars[-96:]],
                curve=[[p.t, round(p.equity, 2), round(p.hold, 2), round(w.equity, 2)]
                       for p, w in zip(points, controls[FAST].points)])
    template = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8-sig")
    html = template.replace("__DATA__", json.dumps(data, allow_nan=False).replace("<", r"\u003c"))
    path = folder / f"{mode}.html"
    atomic(path, html)
    return (f"{utc(end)} UTC | BTC {last.close:.2f} | {a.value(last.close):.2f} USDT "
            f"({rows[0][1]:+.2%}) | propad {rows[0][2]:.2%} | uzavřeno {rows[0][3]} "
            f"| držení BTC {rows[-1][1]:+.2%} | {path}")

