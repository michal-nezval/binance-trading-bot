"""Run: python bot.py once | run | backtest [--start YYYY-MM-DD] [--end YYYY-MM-DD]."""
import argparse
import sqlite3
import time
import uuid
from contextlib import closing
from datetime import datetime
from http.client import HTTPException
from pathlib import Path

import market
from engine import (RULES, VERSION, WARMUP, Account, Costs, Result, fit, month,
                    required_start, signal, simulate)
from market import STEP, stamp
from report import publish


def compare(bars, start, backtest):
    signals = {model: [None] * WARMUP + [signal(bars, i, model) for i in range(WARMUP, len(bars))]
               for model in RULES}
    result = simulate(bars, start, signals=signals)
    controls = {model: simulate(bars, start, fixed=model, signals=signals) for model in RULES}
    if backtest:
        controls["Dvojnásobné náklady"] = simulate(bars, start, Costs(.002, .001), signals=signals)
    return result, controls


def backtest(db, start, end, offline, folder=Path("reports/day")):
    if offline:
        latest = db.execute("SELECT max(t) FROM bars").fetchone()[0]
        if latest is None:
            raise ValueError("Chybí místní data. Spusťte nejdřív backtest online.")
        boundary = latest + STEP
    else:
        boundary = market.current_time() // STEP * STEP
    end = boundary if end is None else end
    if end > boundary or start >= end:
        raise ValueError("Zkontrolujte rozsah testu. Konec musí být po začátku a nejvýše na poslední uzavřené svíčce.")
    bars = market.history(db, required_start(start), end, offline=offline)
    result, controls = compare(bars, start, True)
    return publish("backtest", result, controls, start, end, bars, folder=folder)


def paper(db, folder=Path("reports/day")):
    now = market.current_time()
    boundary = now // STEP * STEP
    row = db.execute("SELECT start, version FROM paper WHERE id=1").fetchone()
    if row and row[1] != VERSION:
        raise ValueError("Jiná verze simulace. Pro nový experiment použijte jiný adresář --data.")
    start = row[0] if row else boundary + STEP
    if start > boundary + STEP:
        raise ValueError("Čas trhu se vrátil před začátek simulace.")
    # Rebuild from immutable history instead of applying the same order twice on restart.
    bars = market.history(db, required_start(min(start, boundary)), boundary)
    bars.append(market.ticker(boundary))
    if not row:
        # Never backdate a trade to an open that predates the first successful poll.
        with db:
            db.execute("INSERT INTO paper VALUES (1, ?, ?)", (start, VERSION))
    if start > boundary:
        result = Result(Account(Costs()))
        q = month(boundary)
        result.selections[q] = fit(bars, (q - bars[0].t) // STEP, result.account.costs)
        controls = {model: Result(Account(Costs())) for model in RULES}
    else:
        result, controls = compare(bars, start, False)
    active = result.account.model or result.selections[month(boundary)][0]
    # Show the most recent completed signal.
    level = signal(bars, len(bars)-1, active)
    return publish("paper", result, controls, start, now, bars, level, folder)


def set_worker(db, token):
    # A new run supersedes the old one. A stale token never prevents a restart.
    with db:
        db.execute("INSERT OR REPLACE INTO worker VALUES (1, ?)", (token,))


def active_worker(db, token):
    return db.execute("SELECT 1 FROM worker WHERE id=1 AND token=?", (token,)).fetchone() is not None


def main():
    parser = argparse.ArgumentParser(description="BTC/USDT • pouze simulované obchody")
    parser.add_argument("--data", type=Path, default=Path("data"), help="adresář experimentu")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("once", help="aktualizovat simulaci jednou")
    sub.add_parser("run", help="aktualizovat simulaci každou minutu")
    sub.add_parser("stop", help="zastavit průběžnou simulaci po dokončení aktualizace")
    test = sub.add_parser("backtest", help="ověřit strategii na historii")
    test.add_argument("--start", default="2026-01-01", type=stamp)
    test.add_argument("--end", type=stamp, help="datum konce (bez tohoto dne)")
    test.add_argument("--offline", action="store_true", help="pouze uložené ceny")
    args = parser.parse_args()
    folder = Path("reports/day") if args.data == Path("data") else args.data / "reports"
    with closing(market.connect(args.data / "btcusdt-15m.sqlite3")) as db:
        if args.cmd == "stop":
            set_worker(db, "")
            print("Požadavek na zastavení uložen. Data zůstávají zachována.")
            return
        token = uuid.uuid4().hex
        if args.cmd == "run":
            set_worker(db, token)
        while True:
            delay = 60
            try:
                if args.cmd == "backtest":
                    print(backtest(db, args.start, args.end, args.offline, folder))
                    return
                print(paper(db, folder), flush=True)
                if args.cmd == "once":
                    return
            except (OSError, ValueError, HTTPException, sqlite3.Error, market.RateLimit) as exc:
                if args.cmd != "run":
                    raise SystemExit(f"Chyba: {exc}") from exc
                delay = getattr(exc, "seconds", delay)
                print(f"{datetime.now():%H:%M:%S} Chyba: {exc} Další pokus za {delay} s.", flush=True)
            for _ in range(delay):
                time.sleep(1)
                if not active_worker(db, token):
                    return


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Simulace zastavena. Při dalším spuštění naváže.")


