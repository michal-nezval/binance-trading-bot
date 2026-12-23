import base64, hashlib, hmac, json, math, tempfile, threading, unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.util import find_spec
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qsl, urlsplit

if not all(map(find_spec, ("numba", "requests", "lightgbm"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import obchod as o

KEY, SECRET = "verejny", base64.b64encode(b"tajne tajne tajne").decode()
NOW = datetime(2026, 12, 23, 0, 15, tzinfo=timezone.utc)
LISTED = {"PF_ADAUSD": dict(lot=1.0, tick=.00001), "PF_XBTUSD": dict(lot=.0001, tick=1.0), "PF_SOLUSD": dict(lot=.01, tick=.01), "PF_SHIBUSD": dict(lot=1000.0, tick=1e-9)}
MARKS = {"PF_ADAUSD": .5, "PF_XBTUSD": 40_000.0, "PF_SOLUSD": 60.0, "PF_SHIBUSD": 4e-6}


class Fake:
    """Napodobenina burzy. Podpis počítá sama podle dokumentace, nikoli kódem obchodníka."""

    def __init__(self):
        self.cash, self.units, self.orders, self.ids, self.nonce = 100.0, {}, [], set(), 0
        self.coins, self.general, self.transfer, self.part, self.trouble = {}, "FULL_ACCESS", "NO_ACCESS", 1.0, []
        self.prices, self.closed, self.suspended, self.eur, self.funding, self.move, self.readings = dict(MARKS), set(), set(), 0.0, {}, 1.0, 0
        self.broken, self.silent, self.blank, self.fills, self.logs, self.history = set(), set(), 0, [], [], True
        self.profit, self.late = [], timedelta(0)
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def reply(self, x, code=200):
                body = json.dumps(dict(x, serverTime=(datetime.now(timezone.utc) - fake.late).isoformat().replace("+00:00", "Z"))).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def handle_call(self):
                u = urlsplit(self.path)
                if u.path.rsplit("/", 1)[-1] in ("instruments", "tickers"):
                    return self.public(u.path.rsplit("/", 1)[-1])
                data = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
                data = data or u.query
                message = hashlib.sha256((data + self.headers["Nonce"] + u.path.replace("/derivatives", "", 1)).encode()).digest()
                good = base64.b64encode(hmac.new(base64.b64decode(SECRET), message, hashlib.sha512).digest()).decode()
                if self.headers["APIKey"] != KEY or self.headers["Authent"] != good or int(self.headers["Nonce"]) <= fake.nonce:
                    return self.reply(dict(result="error", error="authenticationError"))
                fake.nonce = int(self.headers["Nonce"])
                q, name = dict(parse_qsl(data)), u.path.rsplit("/", 1)[-1]
                if name == "check":
                    return self.reply(dict(permissions=dict(general=fake.general, transfer=fake.transfer)))
                if name == "pnlpreferences":
                    return self.reply(dict(result="success", accountWidePnlCurrency="USD", preferences=fake.profit))
                if name == "accounts":
                    coins = {k: dict(value=v) for k, v in fake.coins.items()} | {"EUR": dict(value=fake.eur), "GBP": dict(value=None)}
                    return self.reply(dict(result="success", accounts=dict(cash={}, flex=dict(portfolioValue=fake.worth(), initialMargin=sum(abs(v) * fake.prices[s] for s, v in fake.units.items()) / 10, balanceValue=fake.cash + fake.eur + sum(fake.coins.values()), currencies={"USD": dict(value=fake.cash)} | coins))))
                if name == "openpositions":
                    if fake.blank:
                        fake.blank -= 1
                        return self.reply(dict(result="success", openPositions=[]))
                    return self.reply(dict(result="success", openPositions=[dict(symbol=s, side="long" if v > 0 else "short", size=abs(v), price=1.0, unrealizedFunding=fake.funding.get(s)) for s, v in fake.units.items() if v]))
                if name in ("fills", "account-log") and not fake.history:
                    return self.reply(dict(result="error", error="Unavailable"), 503)
                if name == "fills":                             # podle dokumentace: 100 nejnovějších, starší přes lastFillTime
                    old = datetime.fromisoformat(q["lastFillTime"].replace("Z", "+00:00")) if "lastFillTime" in q else datetime.max.replace(tzinfo=timezone.utc)
                    return self.reply(dict(result="success", fills=[f for f in reversed(fake.fills) if datetime.fromisoformat(f["fillTime"].replace("Z", "+00:00")) < old][:100]))
                if name == "account-log":
                    first, since = int(q.get("from", 1)), int(q.get("since", 0))
                    rows = [r for r in fake.logs if r["id"] >= first and datetime.fromisoformat(r["date"].replace("Z", "+00:00")).timestamp() * 1000 >= since - 1]
                    return self.reply(dict(accountUid="x", logs=rows[:min(int(q.get("count", 500)), fake.page)]))
                if name == "sendorder":
                    return self.order(q)
                self.reply(dict(result="error", error="notFound"), 404)

            def public(self, name):
                fake.readings += 1
                if name == "instruments":
                    return self.reply(dict(result="success", instruments=[dict(symbol=s, tradeable=True, tickSize=v["tick"], contractValueTradePrecision=round(-math.log10(v["lot"]))) for s, v in LISTED.items()]))
                self.reply(dict(result="success", tickers=[dict(symbol=s, markPrice=p, suspended=s in fake.suspended, postOnly=s in fake.closed) for s, p in fake.prices.items()]))
                fake.prices = {s: p * fake.move for s, p in fake.prices.items()}        # trh se mezi čtením cen a pokynem hýbe

            def order(self, q):
                trouble = fake.trouble.pop(0) if fake.trouble else None
                if trouble == "ztraceno":                       # pokyn vůbec nedorazil
                    return self.connection.close()
                if trouble == "limit":
                    return self.reply(dict(result="error", error="apiLimitExceeded"))
                if trouble == "podminky":
                    return self.reply(dict(result="error", errors=[dict(code=397, message="derivatives terms not accepted")]), 403)
                fake.orders.append(q)
                if q["symbol"] in fake.broken:                  # trvale nejednoznačná odpověď bez provedení
                    return self.reply(dict(result="error", error="Unavailable"), 500)
                s, status, events, size = q["symbol"], "placed", [], float(q["size"])
                mark, have, sign, lot = fake.prices[s], fake.units.get(s, 0.0), 1 if q["side"] == "buy" else -1, LISTED[s]["lot"]
                even = lambda v, k: abs(v / k - round(v / k)) < 1e-6
                if q["cliOrdId"] in fake.ids:
                    status = "clientOrderIdAlreadyExist"
                elif datetime.fromisoformat(q["processBefore"].replace("Z", "+00:00")) < datetime.now(timezone.utc) - fake.late:
                    status = "wouldProcessAfterSpecifiedTime"
                elif s in fake.suspended:
                    status = "marketSuspended"
                elif s in fake.closed:
                    status = "marketIsPostOnly"
                elif not even(size, lot) or len(q["size"]) > 14:
                    status = "invalidSize"
                elif not even(float(q["limitPrice"]), LISTED[s]["tick"]):
                    status = "invalidPrice"
                elif (float(q["limitPrice"]) - mark) * sign < 0:
                    status = "iocWouldNotExecute"
                elif q["reduceOnly"] == "true" and have * sign >= 0:
                    status = "wouldNotReducePosition"
                else:
                    done = round((min(size, abs(have)) if q["reduceOnly"] == "true" else size) * fake.part / lot) * lot
                    if done:
                        fake.trade(s, sign * done, mark, q["cliOrdId"])
                    events = [dict(type="EXECUTION", amount=done, price=mark)] if done and s not in fake.silent else []
                fake.ids.add(q["cliOrdId"])
                if trouble == "odpoved":                        # provedeno, ale odpověď se ztratila
                    return self.connection.close()
                if trouble == "500":                            # provedeno, ale burza ohlásí chybu serveru
                    return self.reply(dict(result="error", error="Server Error"), 500)
                if trouble == "neznama":
                    return self.reply(dict(result="error", error="unknownError"))
                if trouble == "podivna":
                    return self.reply(dict(result="success"))
                self.reply(dict(result="success", sendStatus=dict(status=status, orderEvents=events or None)))

            do_GET = do_POST = handle_call

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    page, last = 10_000, datetime.min.replace(tzinfo=timezone.utc)

    def stamp(self):
        self.last = max(datetime.now(timezone.utc) - self.late, self.last + timedelta(milliseconds=1))      # dva záznamy nikdy nemají stejný čas
        return self.last.isoformat(timespec="milliseconds").replace("+00:00", "Z")

    def trade(self, s, amount, price, name=None):
        """Obchod na účtu: pokyn bota, nebo zásah člověka či burzy (bez čísla). Do deníku jdou dva řádky, jak to popisuje Kraken."""
        uid, paid, have = f"u{len(self.fills)}", self.funding.pop(s, None) or 0.0, self.units.get(s, 0.0)
        self.units[s] = round(have + amount, 9)
        self.cash += paid - amount * price - abs(amount) * price * .0005
        self.fills.append(dict(fill_id=uid, order_id=uid, symbol=s, side="buy" if amount > 0 else "sell", size=abs(amount), price=price, fillTime=self.stamp()) | (dict(cliOrdId=name) if name else {}))
        common = dict(date=self.stamp(), execution=uid, info="futures trade", contract=s.lower(), trade_price=price, mark_price=price, realized_funding=paid, fee=abs(amount) * price * .0005)
        self.logs += [dict(common, id=len(self.logs) + 1, asset="usd", new_balance=self.cash), dict(common, id=len(self.logs) + 2, asset=s.lower(), new_balance=self.units[s])]

    def hour(self):
        """Konec hodiny: burza vypořádá financování, zapíše ho do deníku a počítá od nuly."""
        for s, paid in self.funding.items():
            if self.units.get(s) and paid:
                self.cash += paid
                self.logs.append(dict(id=len(self.logs) + 1, date=self.stamp(), execution="", info="funding rate change", asset="usd", contract=s.lower(), realized_funding=paid, trade_price=0.0, mark_price=0.0))
        self.funding = {}

    def worth(self):
        return self.cash + self.eur + sum(self.coins.values()) + sum(v * self.prices[s] for s, v in self.units.items()) + sum(v or 0 for v in self.funding.values())


class TraderTest(unittest.TestCase):
    def setUp(self):
        self.fake, self.tmp = Fake(), tempfile.TemporaryDirectory()
        self.box, self.now = Path(self.tmp.name), NOW
        self.addCleanup(self.fake.server.server_close)
        self.addCleanup(self.fake.server.shutdown)
        self.addCleanup(self.tmp.cleanup)
        (self.box / "bot" / "decisions").mkdir(parents=True)
        (self.box / "bot" / "kontrakty.json").write_text(json.dumps({s: s for s in LISTED}))

    def trader(self, **k):
        return o.Trader(o.Exchange(KEY, SECRET, self.fake.url), self.box / "data", self.box / "bot", pause=0, patience=0, **k)

    def run_day(self, weights=None, days=0, halted=False, **k):
        """Virtuální bot rozhodne (nebo ne) a obchodník udělá jeden průchod."""
        self.now += timedelta(days=days)
        (self.box / "bot" / "state.json").write_text(json.dumps(dict(halted=halted)))
        if weights is not None:
            (self.box / "bot" / "decisions" / f"{self.now:%Y-%m-%d}.json").write_text(json.dumps(dict(day=f"{self.now:%Y-%m-%d} 00:00", weights=weights)))
        self.trader(**k).run(self.now)
        return self.held()

    def held(self):
        return {s: v for s, v in self.fake.units.items() if v}

    def state(self):
        return json.loads((self.box / "data" / "stav.json").read_text())

    TWO = {"PF_ADAUSD": .10, "PF_SOLUSD": -.12}

    def test_reaches_targets_long_and_short(self):
        weights = {**self.TWO, "PF_SHIBUSD": .05}
        self.assertEqual(self.run_day(weights), {"PF_ADAUSD": 20.0, "PF_SOLUSD": -.2, "PF_SHIBUSD": 1_250_000.0})
        self.assertEqual(len(self.fake.orders), 3)
        self.run_day(weights)                                                       # podruhé už není co měnit
        self.assertEqual(len(self.fake.orders), 3)

    def test_balanced_whole_lots(self):
        weights = {"PF_ADAUSD": .1024, "PF_SOLUSD": -.0957, "PF_XBTUSD": .0615}     # 20,48 ADA, 1,595 SOL a 15,375 desetitisícin BTC
        risk = {"PF_ADAUSD": [.9, 1.2, 1e-5], "PF_SOLUSD": [.8, 1.1, 1e-5], "PF_XBTUSD": [.5, 1.0, 1e-5]}
        decision = dict(day=f"{self.now:%Y-%m-%d} 00:00", weights=weights, risk=risk | {"PF_ZRUSENAUSD": [1.0, 1.0, .001]})
        (self.box / "bot" / "decisions" / f"{self.now:%Y-%m-%d}.json").write_text(json.dumps(decision))
        self.assertEqual(o.risks(self.box / "bot", self.now), risk)
        goal = o.whole(weights, 100.0, {}, MARKET, LISTED, risk)
        self.assertEqual({s: round(v / LISTED[s]["lot"], 6) for s, v in goal.items()}, {"PF_ADAUSD": 20, "PF_SOLUSD": -16, "PF_XBTUSD": 2})
        self.fake.part = .5                                                         # částečné plnění se dokončuje ke stejným kusům
        self.run_day()
        self.fake.part = 1.0
        self.run_day()
        held = self.held()
        self.assertEqual({s: round(v / LISTED[s]["lot"], 6) for s, v in held.items()}, {"PF_ADAUSD": 20, "PF_SOLUSD": -16, "PF_XBTUSD": 2})
        count = len(self.fake.orders)
        self.run_day()
        self.assertEqual(len(self.fake.orders), count)
        self.run_day({}, 1)                                                         # bez cílů se zavře všechno
        self.assertEqual(self.held(), {})

    def test_flip_closes_first_and_drops_missing_coin(self):
        self.run_day(self.TWO)
        self.assertEqual(self.run_day({"PF_ADAUSD": -.05}, 1), {"PF_ADAUSD": -9.0})     # po nákladech je účet těsně pod 100, zaokrouhluje se dolů
        self.assertEqual([(q["symbol"], q["reduceOnly"]) for q in self.fake.orders[2:]], [("PF_ADAUSD", "true"), ("PF_SOLUSD", "true"), ("PF_ADAUSD", "false")])

    def test_partial_fill_is_completed_in_next_round(self):
        self.fake.part = .5
        self.assertGreaterEqual(self.run_day({"PF_ADAUSD": .10})["PF_ADAUSD"], 16)
        self.assertEqual(len({q["cliOrdId"] for q in self.fake.orders}), len(self.fake.orders))

    def test_uncertain_answers_never_double_the_position(self):
        for trouble in ("odpoved", "500", "neznama", "podivna"):
            with self.subTest(trouble):
                self.fake.trouble = [trouble]
                self.assertEqual(self.run_day({"PF_ADAUSD": .10}, 1), {"PF_ADAUSD": 20.0})
                self.assertEqual(len(self.fake.orders), 1)
                self.fake.units, self.fake.orders, self.fake.cash = {}, [], 100.0
        self.fake.trouble = ["placed", "placed", "500"]                             # v posledním kole nesmí pozice zůstat cizí
        self.fake.part = .5
        with self.assertRaisesRegex(o.Refused, "Část pokynů neprošla"):
            self.run_day({"PF_ADAUSD": .10}, 1)
        self.fake.part = 1.0
        self.assertEqual(self.run_day(None), {"PF_ADAUSD": 19.0})                   # další průchod téhož dne to dokončí

    def test_lost_order_is_sent_again(self):
        self.fake.trouble = ["ztraceno"]
        self.assertEqual(self.run_day({"PF_ADAUSD": .10}), {"PF_ADAUSD": 20.0})

    def test_after_uncertain_order_no_new_risk_in_that_round(self):
        self.fake.trouble = ["odpoved"]
        self.run_day({"PF_ADAUSD": .10, "PF_SOLUSD": .12})
        self.assertEqual(self.held(), {"PF_ADAUSD": 20.0, "PF_SOLUSD": .2})
        weights = {s: .1 for s in LISTED}
        self.fake.trouble = ["odpoved"] * 3                                         # po třech nejistých se v tom kole přestane přidávat
        self.run_day(weights, 1)
        self.assertEqual({q["cliOrdId"].split("-")[2] for q in self.fake.orders[-1:]}, {str(self.state()["tries"] - 1)})

    def test_money_above_cap_is_not_used(self):
        self.fake.cash = 5_000.0
        self.assertEqual(self.run_day({"PF_ADAUSD": .10}), {"PF_ADAUSD": 20.0})

    def crash(self):
        """ADA spadne a SOL vyroste, bot prodělá přes 20 USD."""
        self.fake.prices |= {"PF_ADAUSD": .05, "PF_SOLUSD": 125.0}

    def test_loss_closes_everything_and_stays_closed_until_resumed(self):
        self.run_day(self.TWO)
        self.crash()
        self.assertEqual(self.run_day(self.TWO, 1), {})
        self.assertEqual(self.run_day(self.TWO, 1), {})
        self.trader().resume()
        self.assertEqual(set(self.run_day(self.TWO, 1)), set(self.TWO))             # po obnovení se ztráta počítá znovu

    def test_loss_guard_works_even_when_everything_else_fails(self):
        problems = dict(bez_rozhodnuti={}, cizi_pozice=dict(units=("PF_XBTUSD", .001)), kryptomeny=dict(coins={"XBT": 50.0}), klic=dict(transfer="FULL_ACCESS"))
        for name, change in problems.items():
            with self.subTest(name):
                self.fake.units, self.fake.cash, self.fake.prices, self.fake.coins, self.fake.transfer = {}, 100.0, dict(MARKS), {}, "NO_ACCESS"
                (self.box / "data" / "stav.json").unlink(missing_ok=True)
                (self.box / "data" / "stav.bak").unlink(missing_ok=True)
                self.run_day(self.TWO, 1)
                if "units" in change:
                    self.fake.units[change["units"][0]] = change["units"][1]
                self.fake.coins, self.fake.transfer = change.get("coins", {}), change.get("transfer", "NO_ACCESS")
                self.crash()
                self.run_day(None, 1)
                self.assertEqual(self.held(), dict([change["units"]]) if "units" in change else {})     # cizí pozice zůstane netknutá

    def test_halted_or_silent_paper_bot_closes(self):
        self.run_day(self.TWO)
        self.assertEqual(self.run_day(None, 1), {"PF_ADAUSD": 20.0, "PF_SOLUSD": -.2})  # druhý den ráno se ještě čeká
        self.assertEqual(self.run_day(None, 1), {})                                 # po dvou dnech ticha se zavře
        self.run_day(self.TWO, 1)
        self.assertEqual(self.run_day(self.TWO, 0, halted=True), {})                # zastavený virtuální bot platí hned, i s dnešním rozhodnutím

    def test_deposit_withdrawal_and_euro_do_not_trigger_the_guard(self):
        self.fake.cash, self.fake.eur = 100.0, 1_000.0
        self.run_day(self.TWO)
        self.fake.eur *= .9                                                         # euro oslabí o 10 %
        self.fake.cash -= 60                                                        # výběr
        self.assertEqual(len(self.run_day(self.TWO, 1)), 2)
        self.assertFalse(self.state()["halted"])

    def test_deposit_does_not_hide_losses(self):
        self.run_day({"PF_ADAUSD": .15, "PF_SOLUSD": .15})
        self.fake.prices |= {"PF_ADAUSD": .25, "PF_SOLUSD": 45.0}                   # ztráta asi 11 USD
        self.run_day(None)
        self.fake.cash += 200                                                       # vklad
        self.fake.prices |= {"PF_ADAUSD": .05, "PF_SOLUSD": 20.0}                   # dalších asi 12 USD
        self.assertEqual(self.run_day(None), {})
        self.assertTrue(self.state()["halted"])

    def test_own_accounting_matches_exchange(self):
        self.fake.trouble = ["placed", "odpoved"]
        self.run_day(self.TWO)
        self.fake.prices |= {"PF_ADAUSD": .55, "PF_SOLUSD": 58.0}
        self.fake.funding = {"PF_ADAUSD": -.02, "PF_SOLUSD": .05}
        t = self.trader()
        t.load()
        v = t.read()
        self.assertAlmostEqual(v.result, self.fake.worth() - 100, 6)
        self.assertAlmostEqual(t.read().result, v.result, 9)                        # opakované čtení nic nepřičte podruhé

    def test_big_manual_position_in_same_coin_is_not_touched(self):
        self.run_day({"PF_XBTUSD": .05})
        self.fake.units["PF_XBTUSD"] += .5
        with self.assertRaisesRegex(o.Refused, "neotevřel bot: PF_XBTUSD"):
            self.run_day({"PF_XBTUSD": .05}, 1)
        for _ in range(3):                                                          # zavře jen svoji část a opakováním neprodá nic navíc
            self.trader().run(self.now, close=True)
            self.assertAlmostEqual(self.fake.units["PF_XBTUSD"], .5)

    def test_rejected_reductions_do_not_add_exposure(self):
        self.fake.cash = 100.0
        self.run_day({s: .15 for s in ("PF_ADAUSD", "PF_SOLUSD", "PF_XBTUSD")})
        with mock.patch.object(o, "GROSS", .5):
            self.fake.closed = {"PF_ADAUSD", "PF_SOLUSD", "PF_XBTUSD"}
            self.run_day({"PF_SHIBUSD": .15}, 1)
        gross = sum(abs(v) * self.fake.prices[s] for s, v in self.fake.units.items())
        self.assertLessEqual(gross, 51)

    def test_closing_follows_a_falling_market_or_says_so(self):
        self.run_day(self.TWO)
        self.fake.move = .985                                                       # každé další čtení cen najde trh o 1,5 % níž
        self.trader().run(self.now, close=True)
        self.assertEqual(self.held(), {})
        self.fake.move = 1.0
        self.trader().resume()
        self.run_day(self.TWO, 1)
        self.fake.closed = {"PF_ADAUSD"}
        with self.assertRaisesRegex(o.Refused, "Zůstaly otevřené pozice bota: PF_ADAUSD"):
            self.trader().run(self.now, close=True)
        self.fake.closed = set()
        self.run_day(None)                                                          # další průchod dozavře
        self.assertEqual(self.held(), {})

    def test_locked_table_does_not_stop_orders(self):
        real = Path.open
        def locked(self_, *a, **k):
            if self_.name == "pokyny.csv":
                raise PermissionError("Excel")
            return real(self_, *a, **k)
        with mock.patch.object(Path, "open", locked):
            self.assertEqual(len(self.run_day(self.TWO)), 2)
        self.run_day(self.TWO)
        self.assertEqual(len((self.box / "data" / "pokyny.csv").read_text().splitlines()), 3)

    def test_second_process_is_refused(self):
        from bot94 import lock
        (self.box / "data").mkdir()
        with lock(self.box / "data" / "lock"), self.assertRaisesRegex(o.Refused, "už běží"):
            self.run_day(self.TWO)

    def test_damaged_state_uses_backup(self):
        self.run_day(self.TWO)
        (self.box / "data" / "stav.json").write_text("")
        self.assertEqual(len(self.run_day(self.TWO)), 2)
        self.assertEqual(len(self.fake.orders), 2)

    def test_refuses_new_trades_with_reason(self):
        for change, text in ((dict(units={"PF_XBTUSD": .01}), "neotevřel bot: PF_XBTUSD"), (dict(coins={"XBT": 50.0}), "kryptoměny jako zajištění"),
                             (dict(transfer="FULL_ACCESS"), "převádět peníze"), (dict(general="READ_ONLY"), "nesmí obchodovat"), (dict(cash=2.0), "jen 2.00 USD")):
            with self.subTest(text):
                old = {k: getattr(self.fake, k) for k in change}
                for k, v in change.items():
                    setattr(self.fake, k, v)
                with self.assertRaisesRegex(o.Refused, text):
                    self.run_day({"PF_ADAUSD": .10})
                for k, v in old.items():
                    setattr(self.fake, k, v)
        self.assertEqual(self.fake.orders, [])

    def test_position_reduced_from_outside_stays_ours(self):
        self.run_day({"PF_ADAUSD": .15, "PF_SOLUSD": -.15})
        self.fake.trade("PF_ADAUSD", -20.0, .52)                                    # člověk nebo burza zavřela část za lepší cenu, než je teď
        self.run_day(None)
        t = self.trader()
        t.load()
        v = t.read()
        self.assertEqual((v.own, v.foreign), ({"PF_ADAUSD": 10.0, "PF_SOLUSD": -.25}, []))
        self.assertAlmostEqual(v.result, self.fake.worth() - 100, 9)
        self.fake.prices["PF_SOLUSD"] = 160.0                                       # ztráta 25 USD na skutečně držené části
        self.assertEqual(self.run_day(None), {})

    def test_repeated_closing_from_outside_uses_each_price_once(self):
        self.run_day({"PF_ADAUSD": .15})
        for price in (.52, .44, .47):
            self.fake.trade("PF_ADAUSD", -5.0, price)
            self.assertAlmostEqual(*self.books(), 9)

    def test_computer_clock_ahead_does_not_spoil_the_books(self):
        for late in (timedelta(minutes=10), timedelta(minutes=-10)):                # hodiny počítače jdou proti burze napřed a pozadu
            with self.subTest(late):
                self.fake.__dict__.update(units={}, cash=100.0, funding={}, fills=[], logs=[], orders=[], ids=set(), late=late, last=datetime.min.replace(tzinfo=timezone.utc))
                for f in (self.box / "data").glob("stav.*"):
                    f.unlink()
                self.run_day({"PF_ADAUSD": .15}, 1)
                self.fake.trade("PF_ADAUSD", -10.0, .47)
                self.assertAlmostEqual(*self.books(), 9)

    def test_interest_liquidation_fee_and_conversion_rows(self):
        self.run_day(self.TWO)
        self.fake.cash -= .25                                                       # úrok
        self.fake.logs.append(dict(id=len(self.fake.logs) + 1, date=self.fake.stamp(), execution="", info="interest payment", asset="usd", contract=None, realized_funding=None, old_balance=1.0, new_balance=.75))
        self.fake.trade("PF_ADAUSD", -20.0, .48)                                    # likvidace s poplatkem navíc, před ní řádek o převodu měny
        uid = self.fake.logs[-1]["execution"]
        for r in self.fake.logs[-2:]:
            r.update(info="futures liquidation", liquidation_fee=.3, id=r["id"] + 1)
        self.fake.logs.insert(-2, dict(id=self.fake.logs[-2]["id"] - 1, date=self.fake.stamp(), execution=uid, info="conversion", asset="eur", contract=None, realized_funding=None, old_balance=1.0, new_balance=.75))
        self.fake.cash -= .3
        self.assertAlmostEqual(*self.books(), 9)

    def test_profit_in_other_currency_is_refused(self):
        self.fake.profit = [dict(symbol="PF_ADAUSD", pnlCurrency="EUR")]
        with self.assertRaisesRegex(o.Refused, "jiné měně než USD: EUR"):
            self.run_day(self.TWO)

    def test_opposite_position_from_outside_is_foreign(self):
        self.run_day(self.TWO)
        self.fake.units["PF_ADAUSD"] = -10.0
        self.trader().run(self.now, close=True)
        self.assertEqual(self.held(), {"PF_ADAUSD": -10.0})

    def test_one_broken_coin_does_not_block_others(self):
        self.fake.broken = {"PF_ADAUSD"}
        with self.assertRaisesRegex(o.Refused, "Část pokynů neprošla: nejisté"):
            self.run_day({s: .1 for s in LISTED})
        self.assertEqual(set(self.held()), set(LISTED) - {"PF_ADAUSD"})
        for _ in range(5):
            self.run_day(None)
        self.assertLessEqual(sum(q["symbol"] == "PF_ADAUSD" for q in self.fake.orders), o.TRIES)

    def test_evening_computer_does_not_close_every_day(self):
        self.now = NOW.replace(hour=17)
        self.run_day(self.TWO)
        f = self.box / "bot" / "decisions" / f"{self.now:%Y-%m-%d}.json"
        f.write_text(json.dumps(json.loads(f.read_text()) | dict(time=self.now.timestamp() * 1000)))
        self.assertEqual(len(self.run_day(None, 1)), 2)
        self.now += timedelta(hours=13)
        self.assertEqual(self.run_day(None), {})

    def test_missing_folder_and_future_date_count_as_silence(self):
        self.run_day(self.TWO)
        for f in (self.box / "bot" / "decisions").iterdir():
            f.unlink()
        (self.box / "bot" / "decisions" / "2031-01-01.json").write_text("{}")
        self.assertEqual(len(self.run_day(None, 1)), 2)
        self.assertEqual(self.run_day(None, 2), {})

    def test_paper_bot_resumed_same_day_waits_for_next_decision(self):
        self.run_day(self.TWO)
        self.assertEqual(self.run_day(None, halted=True), {})
        self.assertEqual(self.run_day(None), {})
        self.assertEqual(len(self.run_day(self.TWO, 1)), 2)

    def test_rebalances_once_a_day_but_guards_always(self):
        self.run_day(self.TWO)
        self.fake.prices["PF_ADAUSD"] = .55
        self.run_day(None)
        self.assertEqual(len(self.fake.orders), 2)
        self.crash()
        self.assertEqual(self.run_day(None), {})

    def test_obstacle_still_allows_reductions(self):
        self.run_day(self.TWO)
        self.fake.units["PF_XBTUSD"] = .001
        with self.assertRaisesRegex(o.Refused, "neotevřel bot"):
            self.run_day({"PF_ADAUSD": -.10, "PF_SHIBUSD": .05}, 1)
        self.assertEqual(self.held(), {"PF_XBTUSD": .001})

    def books(self):
        """Nové čtení stavu včetně deníku. Vrací (výsledek podle bota, skutečný výsledek)."""
        t = self.trader()
        t.load()
        return t.read(True).result, self.fake.worth() - 100

    def test_funding_comes_from_the_ledger(self):
        self.run_day(self.TWO)
        for page in (10_000, 1000):
            self.fake.page = page
            for _ in range(30):                                                     # program celou dobu neběžel, burza vypořádala třicet hodin
                self.fake.funding = {"PF_ADAUSD": -.05, "PF_SOLUSD": .01}
                self.fake.hour()
            self.fake.funding = {"PF_ADAUSD": -.03}
            self.assertAlmostEqual(*self.books(), 9)
        self.run_day({"PF_ADAUSD": .05}, 1)                                         # změna pozice vypořádá zbytek, v deníku je na dvou řádcích
        self.assertAlmostEqual(*self.books(), 9)

    def test_funding_without_the_ledger_is_estimated_and_later_corrected(self):
        self.run_day(self.TWO)
        self.fake.history = False
        self.fake.funding = {"PF_ADAUSD": -.05}
        self.run_day(None)
        self.fake.hour()
        with mock.patch.object(o.Exchange, "now", lambda x: datetime.now(timezone.utc) + timedelta(hours=1)):
            self.assertAlmostEqual(*self.books(), 9)
        self.fake.funding = {"PF_ADAUSD": -.70}                                     # tohle v průběžných čteních nikdy nebylo vidět
        self.fake.hour()
        self.fake.history = True
        self.assertAlmostEqual(*self.books(), 9)

    def test_ledger_reads_all_pages_once(self):
        self.run_day(self.TWO)
        for _ in range(1300):
            self.fake.funding = {"PF_ADAUSD": .001, "PF_SOLUSD": -.002}
            self.fake.hour()
        for _ in range(3):
            t = self.trader()
            t.load()
            self.assertAlmostEqual(t.read(True).result, self.fake.worth() - 100, 6)

    def test_crash_anywhere_keeps_exact_books(self):
        """Program spadne před každým uložením i po něm a po každém pokynu. Ceny se mezitím pohnou o 10 %."""
        real, points = o.Trader.save, 0
        class Crash(BaseException):
            pass
        for history in (True, False):
            for n in range(1, 200):
                left = [n]
                def tick():
                    left[0] -= 1
                    if not left[0]:
                        raise Crash
                def save(t):
                    tick()
                    real(t)
                    tick()
                send = o.Exchange.send
                def sent(x, q):
                    r = send(x, q)
                    tick()
                    return r
                self.fake.__dict__.update(units={}, cash=100.0, prices=dict(MARKS), funding={}, fills=[], logs=[], orders=[], ids=set(), history=True)
                for f in (self.box / "data").glob("stav.*"):
                    f.unlink()
                self.run_day({"PF_ADAUSD": -.05, "PF_XBTUSD": .08})
                self.fake.funding, self.fake.history = {"PF_ADAUSD": .03, "PF_XBTUSD": -.02}, history
                with mock.patch.object(o.Trader, "save", save), mock.patch.object(o.Exchange, "send", sent):
                    try:
                        self.run_day(self.TWO, 1)
                        done = True
                    except Crash:
                        done, points = False, points + 1
                self.fake.prices = {s: p * 1.1 for s, p in self.fake.prices.items()}
                self.fake.funding |= {"PF_SOLUSD": .01} if self.fake.units.get("PF_SOLUSD") else {}
                self.fake.hour()
                if not history:
                    self.books()                                                    # historie ještě nejde přečíst, zapíše se odhad
                    self.fake.history = True
                got, true = self.books()
                self.assertAlmostEqual(got, true, 8, (history, n))
                if done:
                    break
        self.assertGreater(points, 40)

    def lose_answer(self, weights, days=0):
        """Pokyn se provede, ale program spadne dřív, než se dozví výsledek."""
        class Crash(BaseException):
            pass
        send = o.Exchange.send
        def lost(x, q):
            send(x, q)
            raise Crash
        with mock.patch.object(o.Exchange, "send", lost), self.assertRaises(Crash):
            self.run_day(weights, days)

    def test_crash_then_manual_close_then_history_outage(self):
        for size in (.15, -.15):
            with self.subTest(size):
                self.fake.__dict__.update(units={}, cash=100.0, funding={}, fills=[], logs=[], orders=[], ids=set(), history=True)
                for f in (self.box / "data").glob("stav.*"):
                    f.unlink()
                self.lose_answer({"PF_ADAUSD": size}, 1)
                self.fake.trade("PF_ADAUSD", -self.fake.units["PF_ADAUSD"], .52)    # člověk pozici zavře dřív, než bot znovu naběhne
                self.fake.history = False
                self.books()
                self.fake.history = True
                self.assertAlmostEqual(*self.books(), 9)

    def test_own_position_is_not_disowned_after_history_outage(self):
        self.run_day({"PF_ADAUSD": -.10})
        self.fake.history = False
        self.fake.trade("PF_ADAUSD", 20.0, .5)
        self.books()
        self.lose_answer({"PF_ADAUSD": .12}, 1)
        self.fake.history = True
        t = self.trader()
        t.load()
        v = t.read(True)
        self.assertEqual((v.own, v.foreign), (self.held(), []))
        self.assertAlmostEqual(v.result, self.fake.worth() - 100, 9)

    def test_coins_of_the_user_survive_a_crash(self):
        self.run_day({"PF_ADAUSD": .10})
        self.fake.trade("PF_ADAUSD", 15.0, .5)                                      # ruční pozice ve stejné minci
        self.books()
        self.lose_answer({}, 1)
        for _ in range(3):
            self.trader().run(self.now, close=True)
        self.assertEqual(self.held(), {"PF_ADAUSD": 15.0})

    def test_second_half_of_fill_appears_later(self):
        self.lose_answer({"PF_ADAUSD": .10})
        last = self.fake.fills.pop()                                                # historie zatím ukazuje jen polovinu obchodu
        self.fake.fills.append(last | dict(size=8.0, fill_id="prvni"))
        self.books()
        self.fake.fills.append(last | dict(size=12.0, fill_id="druha"))
        self.assertAlmostEqual(*self.books(), 9)
        self.assertEqual(self.state()["own"], {"PF_ADAUSD": 20.0})

    def test_many_fills_are_paged(self):
        self.run_day({"PF_ADAUSD": .10})
        self.fake.trouble = ["odpoved"]
        with mock.patch.object(o.Exchange, "fills", lambda *a: None):               # odpověď se ztratila a historie nejde přečíst
            self.run_day({"PF_ADAUSD": .05}, 1)
        for k in range(350):                                                        # mezitím stovky ručních obchodů s jinou mincí
            self.fake.trade("PF_SHIBUSD", 1000.0 if k % 2 else -1000.0, 4e-6)
        t = self.trader()
        t.load()
        self.assertEqual(len(t.s["open"]), 1)
        t.read(True)
        self.assertEqual((t.s["open"], t.s["soft"], t.s["own"]), ({}, {}, {"PF_ADAUSD": 10.0}))
        self.assertAlmostEqual(t.s["cash"], -10 * .5 - 30 * .5 * .0005, 9)          # 20 koupeno, 10 prodáno, z obojího poplatek

    def test_opposite_interventions_while_history_is_down(self):
        self.run_day({"PF_ADAUSD": .15})
        self.fake.history = False
        self.fake.trade("PF_ADAUSD", -30.0, .47)                                    # člověk zavřel celý long
        self.assertEqual(self.run_day({"PF_ADAUSD": -.05}, 1), {"PF_ADAUSD": -9.0})
        self.fake.trade("PF_ADAUSD", 4.0, .55)                                      # a potom i část nového shortu
        self.books()
        self.assertTrue(self.state()["soft"])
        self.fake.history = True
        self.assertAlmostEqual(*self.books(), 9)
        self.assertEqual(self.state()["soft"], {})

    def test_accepted_without_execution_report(self):
        self.fake.silent = {"PF_ADAUSD"}
        self.assertEqual(self.run_day({"PF_ADAUSD": .10}), {"PF_ADAUSD": 20.0})
        self.trader().run(self.now, close=True)
        self.assertEqual(self.held(), {})

    def test_empty_list_of_positions_is_not_believed(self):
        self.run_day(self.TWO)
        self.fake.blank = 1
        with self.assertRaises(OSError):
            self.run_day(self.TWO, 1)
        self.assertEqual(self.run_day(self.TWO), {"PF_ADAUSD": 19.0, "PF_SOLUSD": -.19} if len(self.fake.orders) > 2 else self.held())

    def test_partial_closing_sends_clean_numbers(self):
        self.run_day({"PF_SOLUSD": .15})
        self.fake.units["PF_SOLUSD"] += 1.0                                         # vedle vlastní části i ruční pozice
        self.fake.part = .6
        with self.assertRaises(o.Refused):
            self.trader().run(self.now, close=True)
        self.assertTrue(all(len(q["size"]) < 6 for q in self.fake.orders), [q["size"] for q in self.fake.orders])

    def test_all_orders_rejected_is_an_error_with_reason(self):
        self.fake.trouble = ["podminky"] * 9
        with self.assertRaisesRegex(o.Refused, "397 derivatives terms not accepted"):
            self.run_day({"PF_ADAUSD": .10})

    def test_dry_run_sends_and_changes_nothing(self):
        self.run_day(self.TWO)
        before, count = (self.box / "data" / "stav.json").read_text(), len(self.fake.orders)
        self.now += timedelta(days=1)
        (self.box / "bot" / "decisions" / f"{self.now:%Y-%m-%d}.json").write_text(json.dumps(dict(day=f"{self.now:%Y-%m-%d} 00:00", weights={"PF_ADAUSD": .05})))
        _, orders, _ = o.dry(self.trader(), self.now)
        self.assertEqual([(q["symbol"], q["side"], q["reduce"]) for q in orders], [("PF_ADAUSD", "sell", True), ("PF_SOLUSD", "buy", True)])
        self.crash()
        _, orders, notes = o.dry(self.trader(), self.now)
        self.assertIn("Vše by se zavřelo", notes[-1])
        self.assertEqual(((self.box / "data" / "stav.json").read_text(), len(self.fake.orders)), (before, count))

    def test_real_exchange_is_locked(self):
        x = o.Exchange(KEY, SECRET)
        x.call = lambda *a, **k: self.fail("spojení se skutečnou burzou")
        for url in ("https://futures.kraken.com", "https://127.0.0.1.example.com", "http://localhost.kraken.com", "https://futures.kraken.com\\@127.0.0.1", "http://127.0.0.1:80@futures.kraken.com", "http://127.0.0.1:80/x", "http://127.0.0.1"):
            x.base = url
            with self.subTest(url), self.assertRaises(o.Locked):
                x.send({})

    def test_redirect_does_not_leak_the_key(self):
        x = o.Exchange(KEY, SECRET, self.fake.url)
        reply = mock.Mock(is_redirect=True)
        with mock.patch.object(x.http, "request", return_value=reply) as send, self.assertRaises(OSError):
            x.call("POST", "/derivatives/api/v3/sendorder", True)
        self.assertIs(send.call_args.kwargs["allow_redirects"], False)

    def test_key_never_appears_in_output(self):
        x = o.Exchange(KEY, SECRET, self.fake.url)
        self.assertNotIn(SECRET, repr(x) + str(x))
        x.secret = base64.b64encode(b"spatny").decode()
        with self.assertRaises(o.Refused) as e:
            x.wallet()
        self.assertNotIn(x.secret, str(e.exception))
        self.run_day(self.TWO)
        stored = "".join(f.read_text(encoding="utf-8") for f in (self.box / "data").iterdir())
        self.assertNotIn(SECRET, stored)
        self.assertNotIn(KEY, stored)


MARKET = {s: (p, True) for s, p in MARKS.items()}


class PlanTest(unittest.TestCase):
    def plan(self, weights, held=None, base=100.0):
        return o.plan(weights, base, held or {}, MARKET, LISTED, "t")

    def test_exact_numbers_without_float_noise(self):
        a = {x["symbol"]: x for x in self.plan({"PF_XBTUSD": .0123, "PF_SHIBUSD": -.0333, "PF_SOLUSD": .0333})}
        self.assertNotIn("PF_XBTUSD", a)                                            # 1,23 USD je méně než nejmenší pokyn 4 USD
        self.assertEqual((a["PF_SHIBUSD"]["size"], a["PF_SHIBUSD"]["limit"]), ("832000", "0.00000396"))
        self.assertEqual((a["PF_SOLUSD"]["size"], a["PF_SOLUSD"]["limit"]), ("0.05", "60.6"))

    def test_limits(self):
        with self.assertRaisesRegex(o.Refused, "expozice"):
            self.plan({"PF_ADAUSD": .8, "PF_SOLUSD": -.8})
        with self.assertRaisesRegex(o.Refused, "jednoho pokynu"):
            self.plan({"PF_ADAUSD": .3})
        self.assertEqual(self.plan({"PF_NEZNAMAUSD": .1}), [])

    def test_small_change_is_ignored_but_closing_is_not(self):
        self.assertEqual(self.plan({"PF_SOLUSD": .0601}, {"PF_SOLUSD": .1}), [])
        self.assertEqual(self.plan({}, {"PF_SOLUSD": .001})[0]["size"], "0.001")

    def test_flip_keeps_every_lot(self):
        a = self.plan({"PF_SOLUSD": -.0121}, {"PF_SOLUSD": .07})
        self.assertEqual([(x["size"], x["reduce"]) for x in a], [("0.07", True), ("0.02", False)])

    def test_whole_lots_keep_the_order_limit(self):
        listed = LISTED | {"PF_SOLUSD": dict(lot=.4, tick=.01)}                     # jeden kus za 24 USD je nad mezí 16 USD
        units = o.whole({"PF_SOLUSD": .15, "PF_ADAUSD": -.15}, 100.0, {}, MARKET, listed, {"PF_SOLUSD": [1.0, 1.0, .001]})
        self.assertEqual((units["PF_SOLUSD"], units["PF_ADAUSD"]), (0.0, -30.0))
        self.assertEqual(o.whole({"PF_SOLUSD": .15}, 100.0, {}, MARKET, LISTED, {}), {})                # staré rozhodnutí bez údajů o riziku
        a = o.plan({"PF_SOLUSD": .003}, 100.0, {"PF_SOLUSD": .3}, MARKET, LISTED, "t", units={"PF_SOLUSD": .1})
        self.assertEqual((a[0]["size"], a[0]["side"]), ("0.2", "sell"))             # rozdíl desetin nesmí ztratit kus

    def test_closing_has_no_upper_limit(self):
        self.assertEqual(self.plan({}, {"PF_SOLUSD": -5.0}, 10.0)[0]["size"], "5")

    def test_translation_of_names(self):
        names = {"BTCUSDT": "PF_XBTUSD", "1000SHIBUSDT": "PF_SHIBUSD", "XBTUSDT": "PF_XBTUSD"}
        self.assertEqual(o.translate({"BTCUSDT": .1, "1000SHIBUSDT": -.05}, names), {"PF_XBTUSD": .1, "PF_SHIBUSD": -.05})
        for weights in ({"ACEUSDT": .1}, {"BTCUSDT": .1, "XBTUSDT": .1}):
            with self.assertRaises(o.Refused):
                o.translate(weights, names)


if __name__ == "__main__":
    unittest.main()
