import json, tempfile, unittest
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

if not all(map(find_spec, ("numba", "requests", "lightgbm"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import numpy as np
import pandas as pd
import requests
import coinbase109 as c

DAY = c.DAY
END = 1_798_070_400_000 // DAY * DAY


def world(n=200, m=30, seed=3):
    """Tabulka bota a k ní svíčky Coinbase. Poslední dva kontrakty jsou po 1000 mincích, jedna mince na Coinbase není."""
    g = np.random.default_rng(seed)
    close = 10 * np.exp(np.cumsum(g.normal(0, .03, (n, m)), 0))
    quote = 1e7 * np.exp(g.normal(0, .5, (n, m)))
    p = SimpleNamespace(index=pd.to_datetime(END - (n - 1 - np.arange(n)) * DAY, unit="ms"), close=close.copy(), d=dict(quote=quote), n=n)
    coins = [f"M{j}" for j in range(m)]
    usd = quote * .02 * np.exp(g.normal(0, .6, (n, m)))
    quotes = {q: {END - (n - t) * DAY: [close[t, j], usd[t, j]] for t in range(n)} for j, q in enumerate(coins)}
    p.close[:, -2:] *= 1000
    quotes["M0"] = {}
    return p, coins, np.ones((n, m), bool), quotes


class CoinbaseTest(unittest.TestCase):
    def setUp(self):
        c.KNOWN.clear()
        self.addCleanup(c.KNOWN.clear)
        clock = mock.patch.object(c.time, "time", lambda: END / 1000 + 200)
        clock.start()
        self.addCleanup(clock.stop)

    def test_same_as_research(self):
        import nova109 as n
        p, coins, ok, quotes = world()
        lab = SimpleNamespace(p=SimpleNamespace(index=p.index, names=coins, close=np.where(np.arange(30) >= 28, p.close / 1000, p.close)), ok={100: ok})
        frame = lambda i: pd.DataFrame({q: pd.Series({pd.Timestamp(t + DAY, unit="ms"): v[i] for t, v in quotes[q].items()}, dtype=float) for q in coins}).reindex(index=p.index, columns=coins)
        with mock.patch.object(n, "turnover", lambda lab: pd.DataFrame(p.d["quote"], p.index, coins)):
            want = n.clean(lab, n.surge(frame(1) / pd.DataFrame(p.d["quote"], p.index, coins)))
        got = c.signal(p, coins, ok, quotes)
        np.testing.assert_allclose(got[70:], want[70:], atol=1e-9)
        self.assertTrue(np.isnan(got[-1, 0]))                                       # mince mimo Coinbase nemá názor
        self.assertTrue(np.isfinite(got[-1, 1:]).all())

    def test_future_and_wrong_coin_are_ignored(self):
        p, coins, ok, quotes = world()
        base = c.signal(p, coins, ok, quotes)[-1]
        quotes["M5"][END] = [1.0, 1e12]                                             # svíčka dne, který ještě neskončil
        np.testing.assert_array_equal(c.signal(p, coins, ok, quotes)[-1], base)
        quotes["M7"] = {t: [v[0] * 1.5, v[1]] for t, v in quotes["M7"].items()}     # stejná zkratka, jiná cena, tedy jiná mince
        self.assertTrue(np.isnan(c.signal(p, coins, ok, quotes)[-1, 7]))

    def test_outage_never_blocks_the_bot(self):
        rows = lambda coin, first, end: {t: [1.0, 5.0] for t in range(first, end, DAY)}
        with tempfile.TemporaryDirectory() as box:
            store = Path(box) / "coinbase.json"
            with mock.patch.object(c, "ask", rows):
                x = c.candles(["BTC", "MATIC"], END, store)
            self.assertEqual((len(x["BTC"]), max(x["BTC"])), (c.SPAN, END - DAY))
            saved = store.read_text()
            c.KNOWN.clear()                                                         # restart programu a výpadek další den
            down = mock.Mock(return_value=None)
            with mock.patch.object(c, "ask", down):
                x = c.candles(["BTC", "MATIC"] + [f"M{k}" for k in range(100)], END + DAY, store)
                self.assertEqual(max(x["BTC"]), END - DAY)                          # rozhodne se z posledních známých dat
                self.assertLess(down.call_count, 15)                                # a po pár neúspěších se přestane čekat
                self.assertEqual(store.read_text(), saved)
                with self.assertRaisesRegex(OSError, "počká na příští spuštění"):   # účet v cloudu bez uložených dat počká
                    c.candles(["BTC"], END + DAY)
            store.write_text("{nedopsáno")
            c.KNOWN.clear()
            with mock.patch.object(c, "ask", rows):
                self.assertEqual(max(c.candles(["BTC"], END, store)["BTC"]), END - DAY)

    def test_signal_holds_a_week_after_outage(self):
        p, coins, ok, quotes = world()
        full = c.signal(p, coins, ok, quotes)
        for days, alive in ((1, True), (7, True), (8, False)):
            cut = {q: {t: v for t, v in x.items() if t < END - days * DAY} for q, x in quotes.items()}
            got = c.signal(p, coins, ok, cut)
            self.assertEqual(np.isfinite(got[-1]).any(), alive, days)
            np.testing.assert_array_equal(got[-1 - days], full[-1 - days])

    def test_missing_last_candle_is_asked_again(self):
        old = {END - 2 * DAY: [1.0, 5.0]}
        ask = mock.Mock(side_effect=[old, old | {END - DAY: [1.0, 6.0]}])
        with mock.patch.object(c, "ask", ask):
            self.assertIn(END - DAY, c.candles(["BTC"], END)["BTC"])
        self.assertNotEqual(ask.call_args_list[0].args, ask.call_args_list[1].args)

    def test_each_coin_is_asked_once_a_day(self):
        ask = mock.Mock(side_effect=lambda coin, first, end: {} if coin == "ABC" else {end - DAY: [1.0, 5.0]})
        with mock.patch.object(c, "ask", ask):
            for _ in range(2):
                c.candles(["BTC", "ABC"], END)
            self.assertEqual(ask.call_count, 2)
            c.candles(["BTC", "ABC"], END + DAY)
        self.assertEqual(ask.call_count, 4)

    def test_catching_up_asks_once_and_hides_the_future(self):
        ask = mock.Mock(side_effect=lambda coin, first, end: {t: [1.0, 5.0] for t in range(first, end, DAY)})
        with mock.patch.object(c, "ask", ask):
            for back in (3, 2, 1, 0):
                x = c.candles(["BTC"], END - back * DAY)
                self.assertEqual(max(x["BTC"]), END - (back + 1) * DAY)
        self.assertEqual(ask.call_count, 1)

    def test_answer_of_coinbase(self):
        reply = mock.Mock(status_code=200, json=lambda: [[END // 1000 - 86400, 9, 12, 10, 11, "3.5"]])
        with mock.patch.object(c.HTTP, "get", return_value=reply) as get, mock.patch.object(c.time, "sleep"):
            self.assertEqual(c.ask("BTC", END - 5 * DAY, END), {END - DAY: [11.0, 3.5 * 32 / 3]})
            self.assertEqual(get.call_args.kwargs["params"]["end"], pd.Timestamp(END - DAY, unit="ms").strftime("%Y-%m-%dT%H:%M:%SZ"))
            reply.status_code = 404
            self.assertEqual(c.ask("ABC", END - 5 * DAY, END), {})
            get.side_effect = requests.ConnectionError
            self.assertIsNone(c.ask("BTC", END - 5 * DAY, END))

    def test_mapping_is_the_same_as_in_research(self):
        import burzy109
        self.assertEqual(c.OTHER, burzy109.OTHER)


if __name__ == "__main__":
    unittest.main()
