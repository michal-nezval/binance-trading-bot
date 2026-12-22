import base64, hashlib, hmac, json, tempfile, threading, unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.util import find_spec
from pathlib import Path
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
        self.coins, self.transfer, self.part, self.trouble = {}, "NO_ACCESS", 1.0, []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def reply(self, x, code=200):
                body = json.dumps(dict(x, serverTime=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"))).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def handle_call(self):
                u, data = urlsplit(self.path), self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
                data = data or u.query
                message = hashlib.sha256((data + self.headers["Nonce"] + u.path.replace("/derivatives", "", 1)).encode()).digest()
                good = base64.b64encode(hmac.new(base64.b64decode(SECRET), message, hashlib.sha512).digest()).decode()
                if self.headers["APIKey"] != KEY or self.headers["Authent"] != good or int(self.headers["Nonce"]) <= fake.nonce:
                    return self.reply(dict(result="error", error="authenticationError"))
                fake.nonce = int(self.headers["Nonce"])
                q, name = dict(parse_qsl(data)), u.path.rsplit("/", 1)[-1]
                if name == "check":
                    return self.reply(dict(permissions=dict(general="FULL_ACCESS", transfer=fake.transfer)))
                if name == "accounts":
                    coins = {k: dict(value=v) for k, v in fake.coins.items()}
                    return self.reply(dict(result="success", accounts=dict(cash={}, flex=dict(portfolioValue=fake.worth(), balanceValue=fake.worth() + sum(fake.coins.values()), currencies={"USD": dict(value=fake.cash)} | coins))))
                if name == "openpositions":
                    return self.reply(dict(result="success", openPositions=[dict(symbol=s, side="long" if v > 0 else "short", size=abs(v), price=1.0) for s, v in fake.units.items() if v]))
                if name == "sendorder":
                    return self.order(q)
                self.reply(dict(result="error", error="notFound"), 404)

            def order(self, q):
                trouble = fake.trouble.pop(0) if fake.trouble else None
                if trouble == "ztraceno":                       # pokyn vůbec nedorazil
                    return self.connection.close()
                if trouble == "limit":
                    return self.reply(dict(result="error", error="apiLimitExceeded"))
                fake.orders.append(q)
                status, events, size, mark = "placed", [], float(q["size"]), MARKS[q["symbol"]]
                have, sign = fake.units.get(q["symbol"], 0.0), 1 if q["side"] == "buy" else -1
                late = datetime.fromisoformat(q["processBefore"].replace("Z", "+00:00")) < datetime.now(timezone.utc)
                if q["cliOrdId"] in fake.ids:
                    status = "clientOrderIdAlreadyExist"
                elif late:
                    status = "wouldProcessAfterSpecifiedTime"
                elif abs(size / LISTED[q["symbol"]]["lot"] - round(size / LISTED[q["symbol"]]["lot"])) > 1e-6:
                    status = "invalidSize"
                elif (float(q["limitPrice"]) - mark) * sign < 0:
                    status = "iocWouldNotExecute"
                elif q["reduceOnly"] == "true" and (have * sign >= 0 or size > abs(have) + 1e-9):
                    status = "wouldNotReducePosition"
                else:
                    done = round(size * fake.part / LISTED[q["symbol"]]["lot"]) * LISTED[q["symbol"]]["lot"]
                    fake.units[q["symbol"]] = round(have + sign * done, 9)
                    fake.cash -= sign * done * mark + done * mark * .0005
                    events = [dict(type="EXECUTION", amount=done, price=mark)] if done else []
                fake.ids.add(q["cliOrdId"])
                if trouble == "odpoved":                        # provedeno, ale odpověď se ztratila
                    return self.connection.close()
                self.reply(dict(result="success", sendStatus=dict(status=status, orderEvents=events)))

            do_GET = do_POST = handle_call

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def worth(self):
        return self.cash + sum(v * MARKS[s] for s, v in self.units.items())


class TraderTest(unittest.TestCase):
    def setUp(self):
        self.fake, self.box = Fake(), tempfile.TemporaryDirectory()
        self.addCleanup(self.fake.server.server_close)
        self.addCleanup(self.fake.server.shutdown)
        self.addCleanup(self.box.cleanup)

    def trader(self, **k):
        return o.Trader(o.Exchange(KEY, SECRET, self.fake.url), Path(self.box.name) / "data", Path(self.box.name) / "bot", pause=0, patience=0, **k)

    def run_step(self, weights, now=NOW, **k):
        return self.trader(**k).step(weights, LISTED, MARKS, now)

    def test_reaches_targets_long_and_short(self):
        held = self.run_step({"PF_ADAUSD": .10, "PF_SOLUSD": -.12, "PF_SHIBUSD": .05})
        self.assertEqual(held, {"PF_ADAUSD": 20.0, "PF_SOLUSD": -.2, "PF_SHIBUSD": 1_250_000.0})
        self.assertEqual(len(self.fake.orders), 3)
        self.run_step({"PF_ADAUSD": .10, "PF_SOLUSD": -.12, "PF_SHIBUSD": .05})     # podruhé už není co měnit
        self.assertEqual(len(self.fake.orders), 3)

    def test_flip_closes_first_and_drops_missing_coin(self):
        self.run_step({"PF_ADAUSD": .10, "PF_SOLUSD": -.12})
        held = self.run_step({"PF_ADAUSD": -.05}, NOW + timedelta(days=1))
        self.assertEqual(held, {"PF_ADAUSD": -9.0})                                 # po nákladech je účet těsně pod 100, zaokrouhluje se dolů
        flags = [(q["symbol"], q["reduceOnly"]) for q in self.fake.orders[2:]]
        self.assertEqual(flags, [("PF_ADAUSD", "true"), ("PF_SOLUSD", "true"), ("PF_ADAUSD", "false")])

    def test_partial_fill_is_completed_in_next_round(self):
        self.fake.part = .5
        held = self.run_step({"PF_ADAUSD": .10})
        self.assertGreaterEqual(held["PF_ADAUSD"], 17)
        self.assertEqual(len({q["cliOrdId"] for q in self.fake.orders}), len(self.fake.orders))

    def test_lost_answer_does_not_double_the_position(self):
        self.fake.trouble = ["odpoved"]
        held = self.run_step({"PF_ADAUSD": .10})
        self.assertEqual(held, {"PF_ADAUSD": 20.0})
        self.assertEqual(len(self.fake.orders), 1)

    def test_lost_order_is_sent_again(self):
        self.fake.trouble = ["ztraceno"]
        self.assertEqual(self.run_step({"PF_ADAUSD": .10}), {"PF_ADAUSD": 20.0})

    def test_after_uncertain_order_no_new_risk_in_that_round(self):
        self.fake.trouble = ["odpoved"]
        self.run_step({"PF_ADAUSD": .10, "PF_SOLUSD": .12})
        self.assertEqual([q["symbol"] for q in self.fake.orders], ["PF_ADAUSD", "PF_SOLUSD"])
        self.assertIn("-2-", self.fake.orders[1]["cliOrdId"])

    def test_money_above_cap_is_not_used(self):
        self.fake.cash = 5_000.0
        self.assertEqual(self.run_step({"PF_ADAUSD": .10}), {"PF_ADAUSD": 20.0})

    def test_loss_closes_everything_and_stays_closed(self):
        self.run_step({"PF_ADAUSD": .10, "PF_SOLUSD": -.12})
        self.fake.cash -= 25
        self.assertEqual(self.run_step({"PF_ADAUSD": .10}, NOW + timedelta(days=1)), {})
        self.fake.cash += 25
        self.assertEqual(self.run_step({"PF_ADAUSD": .10}, NOW + timedelta(days=2)), {})

    def test_loss_is_measured_against_traded_money(self):
        self.fake.cash = 1_000.0
        self.run_step({"PF_ADAUSD": .10})
        self.fake.cash -= 21                                                        # 2 % účtu, ale 21 % obchodované částky
        self.assertEqual(self.run_step({"PF_ADAUSD": .10}, NOW + timedelta(days=1)), {})

    def test_refuses_foreign_position_coins_and_transfer_key(self):
        self.fake.units = {"PF_XBTUSD": .01}
        with self.assertRaisesRegex(o.Refused, "neotevřel bot: PF_XBTUSD"):
            self.run_step({"PF_ADAUSD": .10})
        self.fake.units, self.fake.coins = {}, {"XBT": 50.0}
        with self.assertRaisesRegex(o.Refused, "kryptoměny jako zajištění"):
            self.run_step({"PF_ADAUSD": .10})
        self.fake.coins, self.fake.transfer = {}, "FULL_ACCESS"
        with self.assertRaisesRegex(o.Refused, "převádět peníze"):
            self.run_step({"PF_ADAUSD": .10})
        self.assertEqual(self.fake.orders, [])

    def test_close_all(self):
        self.run_step({"PF_ADAUSD": .10, "PF_SOLUSD": -.12})
        self.assertEqual(self.trader().close_all(LISTED, MARKS, NOW), {})
        self.assertTrue(all(q["reduceOnly"] == "true" for q in self.fake.orders[2:]))
        self.assertEqual(self.run_step({"PF_ADAUSD": .10}), {})                     # zastavený zůstane, dokud ho člověk neobnoví

    def test_real_exchange_is_locked(self):
        x = o.Exchange(KEY, SECRET)
        x.call = lambda *a, **k: self.fail("spojení se skutečnou burzou")
        with self.assertRaises(o.Locked):
            x.send(dict(id="a", symbol="PF_ADAUSD", side="buy", size="1", limit="1", reduce=False))
        for url in ("https://futures.kraken.com", "https://127.0.0.1.example.com", "http://localhost.kraken.com", "https://futures.kraken.com@127.0.0.1.cz"):
            x.base = url
            with self.assertRaises(o.Locked):
                x.send({})

    def test_key_never_appears_in_output(self):
        x = o.Exchange(KEY, SECRET, self.fake.url)
        self.assertNotIn(SECRET, repr(x) + str(x))
        x.secret = base64.b64encode(b"spatny").decode()
        with self.assertRaises(o.Refused) as e:
            x.wallet()
        self.assertNotIn(x.secret, str(e.exception))
        self.run_step({"PF_ADAUSD": .10})
        stored = "".join(f.read_text(encoding="utf-8") for f in (Path(self.box.name) / "data").iterdir())
        self.assertNotIn(SECRET, stored)
        self.assertNotIn(KEY, stored)


class PlanTest(unittest.TestCase):
    def plan(self, weights, held=None, base=100.0):
        return o.plan(weights, base, held or {}, MARKS, LISTED, "t")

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

    def test_old_decision_is_refused(self):
        with tempfile.TemporaryDirectory() as box:
            f = Path(box) / "decisions"
            f.mkdir()
            (f / "2026-12-22.json").write_text(json.dumps(dict(day="2026-12-22 00:00", weights={})))
            with self.assertRaises(o.Refused):
                o.decision(box, NOW)

    def test_translation_of_names(self):
        listed = {"PF_XBTUSD", "PF_SHIBUSD", "PF_ADAUSD"}
        got, left = o.translate({"BTCUSDT": .1, "1000SHIBUSDT": -.05, "ACEUSDT": .02}, listed, {"BTC": ("XBT",)}, {"BTC", "SHIB", "ADA", "ACE"})
        self.assertEqual((got, left), ({"PF_XBTUSD": .1, "PF_SHIBUSD": -.05}, ["ACEUSDT"]))


if __name__ == "__main__":
    unittest.main()
