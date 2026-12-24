import json, tempfile, threading, unittest
from concurrent.futures import ThreadPoolExecutor
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import numpy as np

if not all(map(find_spec, ("numba", "requests", "lightgbm"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import bot94 as b
import eu2_bot as o

NOW = 460_000 * b.HOUR + 1_100_000
OLD = str(NOW - 30 * b.DAY)


def contract(base, value="1", listed=OLD, **more):
    return dict(instFamily=f"{base}-USD_UM_XPERP", instId=f"{base}-USD_UM_XPERP-310101", ruleType="xperp", instCategory="1", state="live", settleCcy="USD", ctVal=value, ctMult="1", lotSz="1", listTime=listed) | more


LISTED = [contract("BONK", "100000"), contract("BTC"), contract("JUP", "10"), contract("NEWCOIN", listed=str(NOW - b.DAY)), contract("WRONG"), contract("AAPL", instCategory="3"), contract("THIN")]
PRICE = {"BONK": (1.9e-6, 1.902e-6), "BTC": (40_000.0, 40_001.0), "JUP": (.1998, .2002), "NEWCOIN": (1.0, 1.001), "WRONG": (5.0, 5.01), "THIN": (1.0, 1.03)}
MARKS = {"1000BONKUSDT": .0019, "BTCUSDT": 40_000.0, "JUPUSDT": .2, "NEWCOINUSDT": 1.0, "WRONGUSDT": 1.0, "THINUSDT": 1.01, "NIKDEUSDT": 3.0}


def answer(path, **q):
    name = lambda a: f"{a}-USD_UM_XPERP-310101"
    if path == "public/instruments":
        return LISTED
    if path == "market/tickers":
        return [dict(instId=name(a), bidPx=str(x), askPx=str(y)) for a, (x, y) in PRICE.items()]
    if path == "public/mark-price":
        return [dict(instId=name(a), markPx=str((x + y) / 2)) for a, (x, y) in PRICE.items()]
    if path == "market/books":
        x, y = PRICE[q["instId"].split("-")[0]]
        return [dict(bids=[[str(x * .99), "9", "0", "1"], [str(x), "3", "0", "1"]], asks=[[str(y), "4", "0", "1"], [str(y * 1.01), "9", "0", "1"]])]
    return [dict(fundingTime=str(NOW - k * 4 * b.HOUR), fundingRate="0.1", realizedRate=str(.0001 * k)) for k in range(5)]


class PublicDataTest(unittest.TestCase):
    def setUp(self):
        sessions = mock.patch.object(o.requests, "Session")
        self.addCleanup(sessions.stop)
        self.session = sessions.start()
        local = mock.patch.object(o, "HTTP", threading.local())
        self.addCleanup(local.stop)
        local.start()
        wait = mock.patch.object(o.time, "sleep")
        self.addCleanup(wait.stop)
        self.wait = wait.start()

    def test_isolated_connections(self):
        gate = threading.Barrier(2)
        def worker(n):
            gate.wait(timeout=5)
            for _ in range(2):
                o.ask("public/funding-rate-history", instId=str(n))
            return o.HTTP.session
        def make():
            conn = mock.Mock()
            conn.get.return_value.json.return_value = {"code": "0", "data": []}
            return conn
        self.session.side_effect = make
        with ThreadPoolExecutor(2) as pool:
            a, c = pool.map(worker, (1, 2))
        self.assertIsNot(a, c)
        self.assertEqual((a.get.call_count, c.get.call_count), (2, 2))

    def test_disconnect_then_recovery_credits_only_once(self):
        stale, fresh = mock.Mock(), mock.Mock()
        self.session.side_effect = [stale, fresh]
        stale.get.side_effect = o.requests.ConnectionError("RemoteDisconnected")
        fresh.get.return_value.json.return_value = dict(code="0", data=[
            dict(fundingTime=str(NOW), realizedRate=".001")])
        api = o.Both.__new__(o.Both)
        api.o, api.oq = {"ABC": ("ABC-USD", 1, 1, 1)}, {"ABC-USD": dict(bidPx="9", askPx="11")}
        bot = b.Bot.__new__(b.Bot)
        bot.api = api
        bot.s = dict(units={"ABC": 2}, cash=100., funding=0., funded=NOW - b.HOUR)
        bot.collect(NOW)
        bot.collect(NOW + 1000)
        stale.close.assert_called_once()
        self.assertEqual(stale.get.call_args, fresh.get.call_args)
        self.assertEqual(fresh.get.call_count, 1)
        self.assertEqual(len(bot.s["pending"]), 1)
        self.assertAlmostEqual(bot.s["cash"], 99.98)
        self.assertEqual(bot.s["funded"], NOW)

    def test_persistent_failure_is_reported_after_three_attempts(self):
        self.session.return_value.get.side_effect = o.requests.Timeout("timeout")
        with self.assertRaisesRegex(OSError, "OKX public/funding-rate-history ABC"):
            o.ask("public/funding-rate-history", instId="ABC")
        self.assertEqual(self.session.return_value.get.call_count, 3)
        self.assertEqual(self.wait.call_count, 2)

    def test_respect_rate_limit(self):
        reply = o.requests.Response()
        reply.status_code = 429
        self.session.return_value.get.return_value = reply
        with self.assertRaisesRegex(OSError, "429"):
            o.ask("market/tickers")
        self.wait.assert_not_called()


class BothTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        a = self.a = o.Both.__new__(o.Both)
        a.at, a.quotes, a.rates, a.o, a.oq, a.places = NOW, {}, {}, {}, {}, Path(self.tmp.name) / "burzy.json"
        busy = np.tile([True, False], (60, 1))                  # BTC se na Krakenu obchoduje, JUP tam kontrakt má, ale spí
        a.k = SimpleNamespace(jobs={"BTCUSDT": ("PF_XBTUSD", 1.0), "JUPUSDT": ("PF_JUPUSD", 1.0)}, lot={"BTCUSDT": .0001, "JUPUSDT": 1.0}, at={"BTCUSDT": 0, "JUPUSDT": 1}, open=busy,
                              allow=lambda s, day, rows=90: np.array([[x == "BTCUSDT" for x in s]] * rows))
        for name, value in (("contracts", lambda s: {x: dict(step=1.0, minimum=5.0) for x in MARKS}), ("marks", lambda s: dict(MARKS)), ("spot_bases", lambda s: {"BONK", "BTC", "JUP"})):
            p = mock.patch.object(b.Binance, name, value)
            p.start(), self.addCleanup(p.stop)
        kraken = dict(tickers=[dict(symbol=x, markPrice=p, bid=p, ask=p) for x, p in (("PF_XBTUSD", 40_000.5), ("PF_JUPUSD", .2))] + [dict(symbol=f"PF_C{i}USD", markPrice=1.0) for i in range(50)])
        for target, value in ((o, answer), (o.e, lambda url, **q: kraken)):
            p = mock.patch.object(target, "ask", value)
            p.start(), self.addCleanup(p.stop)
        a.o = a.listing()

    def test_each_coin_goes_where_it_trades(self):
        self.assertEqual(set(self.a.o), {"1000BONKUSDT", "JUPUSDT", "THINUSDT"})      # BTC má Kraken, nová, cizí a akciová mince se vynechá
        self.assertEqual(json.loads(self.a.places.read_text()), {"BTCUSDT": "Kraken", "JUPUSDT": "OKX", "1000BONKUSDT": "OKX", "THINUSDT": "OKX"})

    def test_held_coin_stays_on_its_exchange(self):
        self.a.held = {"JUPUSDT"}
        self.a.k.open[:] = True                                 # Kraken mezitím ožil
        self.assertIn("JUPUSDT", self.a.listing())
        with mock.patch.dict(PRICE, {"JUP": (0.0, .2002)}):     # ani chvilkově prázdná nabídka drženou minci z OKX nevyhodí
            self.assertIn("JUPUSDT", self.a.listing())
        with mock.patch(f"{__name__}.LISTED", [i for i in LISTED if "JUP" not in i["instId"]]):
            self.assertNotIn("JUPUSDT", self.a.listing())       # kontrakt zrušený burzou ano
        self.a.places.write_text(json.dumps({"JUPUSDT": "OKX"}), encoding="utf-8")
        self.a.held = set()
        self.assertNotIn("JUPUSDT", self.a.listing())
        self.a.places.write_text("{", encoding="utf-8")         # poškozený soubor bota nezastaví
        self.assertIn("1000BONKUSDT", self.a.listing())

    def test_bot_tells_holdings_before_the_first_listing(self):
        box = Path(self.tmp.name)
        with mock.patch.object(b.Bot, "__init__", lambda bot, api, data, *a: bot.__dict__.update(api=api, data=data, s=dict(units={"JUPUSDT": 3.0}))):
            o.Bot(self.a, box, box, "97EU2C")
        self.assertEqual((self.a.held, self.a.places), ({"JUPUSDT"}, box / "burzy.json"))

    def test_units_of_binance(self):
        marks, c = self.a.marks(), self.a.contracts()
        self.assertAlmostEqual(marks["1000BONKUSDT"], .001901)
        self.assertEqual((marks["BTCUSDT"], round(marks["JUPUSDT"], 9)), (40_000.5, .2))
        self.assertEqual((c["1000BONKUSDT"]["step"], c["JUPUSDT"]["step"], c["BTCUSDT"]["step"]), (100.0, 10.0, .0001))
        self.assertAlmostEqual(c["1000BONKUSDT"]["minimum"], .1901)
        bids, asks = self.a.book("1000BONKUSDT")
        np.testing.assert_allclose((bids[0], asks[0]), ((.0019, 300.0), (.001902, 400.0)))
        self.assertAlmostEqual(self.a.half("JUPUSDT"), .001)
        with self.assertRaises(OSError):
            self.a.book("THINUSDT")                             # rozpětí 3 %

    def test_wide_market_is_not_allowed(self):
        self.a.marks()
        x = self.a.allow(["BTCUSDT", "1000BONKUSDT", "THINUSDT", "NIKDEUSDT"], 0, 5)
        self.assertEqual(x.shape, (5, 4))
        self.assertEqual(x[-1].tolist(), [True, True, False, False])
        self.a.k.allow = lambda s, day, rows=90: np.ones((rows, len(s)), bool)       # ani souhlas Krakenu široký trh na OKX nepovolí
        self.assertEqual(self.a.allow(["THINUSDT"], 0, 5)[-1].tolist(), [False])
        with mock.patch.dict(PRICE, {"JUP": (.1986, .2014)}):                         # poloviční rozpětí 70 bodů
            self.a.marks()
            self.assertFalse(self.a.allow(["JUPUSDT"], 0, 5).any())
            self.a.held = {"JUPUSDT"}                                                 # držená pozice se smí upravovat do 90 bodů
            self.assertTrue(self.a.allow(["JUPUSDT"], 0, 5).all())

    def test_removed_or_broken_contract_does_not_stop_the_bot(self):
        self.a.marks()
        real = o.ask
        def broken(path, **q):
            if path == "public/mark-price":
                return real(path, **q) + [dict(instId="CIZI-USD_UM_XPERP-310101", markPx="")] + [dict(instId="JUP-USD_UM_XPERP-310101", markPx="")]
            return [i for i in real(path, **q) if "BONK" not in i.get("instId", "")] if path == "market/tickers" else real(path, **q)
        with mock.patch.object(o, "ask", broken):
            marks = self.a.marks()
            self.assertEqual(self.a.paid("1000BONKUSDT", 0, NOW), [])               # kontrakt z kotací zmizel
        self.assertEqual(marks["JUPUSDT"], .2)                                      # bez ceny OKX platí cena z Binance

    def test_funding_is_the_settled_rate(self):
        self.a.marks()
        x = self.a.paid("JUPUSDT", NOW - 9 * b.HOUR, NOW)
        self.assertEqual([(t, round(r, 6)) for t, r, _ in x], [(NOW - 8 * b.HOUR, .0002), (NOW - 4 * b.HOUR, .0001), (NOW, 0.0)])
        self.assertAlmostEqual(x[0][2], .2)


if __name__ == "__main__":
    unittest.main()
