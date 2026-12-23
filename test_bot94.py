import json, tempfile, time, unittest
from importlib.util import find_spec
from unittest import mock
from pathlib import Path
import numpy as np

if not all(map(find_spec, ("numba", "requests", "lightgbm"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import bot94 as b

START = 1_791_000_000_000 // b.DAY * b.DAY


class Fake:
    """Malá burza s 60 kontrakty. Akcie TSLA nemá spotový pár a nesmí se obchodovat."""

    def __init__(self, n=60, seed=1):
        rng = np.random.default_rng(seed)
        self.bases = ["BTC", "ETH", "1000PEPE", "TSLA"] + [f"C{i}" for i in range(n - 4)]
        self.t0 = START - 260 * b.DAY
        self.path = 100 * np.exp(np.cumsum(rng.normal(0, .04, (330, n)), 0))
        self.rates = rng.normal(.0001, .0002, n)
        self.clock, self.gone, self.fail, self.thin = START + 180_000, set(), False, None

    def i(self, a):
        return self.bases.index(a[:-4])

    def now(self):
        return self.clock

    def contracts(self):
        return {a + "USDT": dict(base=a, onboard=self.t0, step=.001, minimum=5.) for a in self.bases if a + "USDT" not in self.gone}

    def spot_bases(self):
        return {"PEPE" if a == "1000PEPE" else a for a in self.bases if a != "TSLA"}

    def turnover(self):
        return {a + "USDT": 1e8 for a in self.bases}

    def days(self, a, end):
        k = (end - self.t0) // b.DAY
        return [(self.t0 + d * b.DAY, self.path[d, self.i(a)] * 1.01, self.path[d, self.i(a)], 1e8 + self.i(a)) for d in range(k - 200, k)]

    def funding(self, a, start, end):
        first = -(-start // (8 * b.HOUR)) * 8 * b.HOUR
        return [(at, self.rates[self.i(a)], self.price(a, at)) for at in range(first, end + 1, 8 * b.HOUR)]

    def price(self, a, at):
        return self.path[(at - self.t0) // b.DAY - 1, self.i(a)]

    def marks(self):
        return {a + "USDT": self.price(a + "USDT", self.clock) for a in self.bases if a + "USDT" not in self.gone}

    def book(self, a):
        if self.fail:
            raise OSError("výpadek")
        p, size = self.price(a, self.clock), self.thin or 1e9
        return [(p * .9995, size)], [(p * 1.0005, size)]


class BotTest(unittest.TestCase):
    def setUp(self):
        self.box = tempfile.TemporaryDirectory()
        self.said = []
        quiet = mock.patch.object(b, "say", lambda *p: self.said.append(" ".join(map(str, p))))
        quiet.start()
        self.addCleanup(quiet.stop)
        self.api = Fake()
        self.bot = self.make()

    def tearDown(self):
        self.box.cleanup()

    def make(self):
        return b.Bot(self.api, Path(self.box.name) / "data", Path(self.box.name) / "report")

    def rows(self, name):
        return b.pd.read_csv(Path(self.box.name) / "data" / name)

    def test_first_day_opens_neutral_portfolio_without_stocks(self):
        s = self.bot.step()
        value = {a: q * s["marks"][a] for a, q in s["units"].items()}
        self.assertGreater(len(value), 30)
        self.assertNotIn("TSLAUSDT", value)
        self.assertLess(abs(sum(value.values())), .1 * b.CAPITAL)
        self.assertLessEqual(sum(map(abs, value.values())), 1.01 * b.CAPITAL)
        self.assertLessEqual(max(map(abs, value.values())), .051 * b.CAPITAL)
        self.assertLess(s["equity"], b.CAPITAL)            # zaplacené náklady

    def test_same_day_trades_once_and_state_survives_restart(self):
        n = self.bot.step()["trades"]
        self.api.clock += 3 * b.HOUR
        self.bot = self.make()
        s = self.bot.step()
        self.assertEqual(s["trades"], n)
        self.api.clock += b.DAY
        self.assertGreater(self.bot.step()["trades"], n)

    def test_books_balance(self):
        for _ in range(5):
            s = self.bot.step()
            self.api.clock += b.DAY // 2
        t, f = self.rows("trades.csv"), self.rows("funding.csv")
        flow = np.where(t.side == "nákup", -t.qty * t.price, t.qty * t.price).sum()
        self.assertAlmostEqual(s["cash"], b.CAPITAL + flow - (t.qty * t.price * b.FEE).sum() + f.amount.sum(), places=3)
        self.assertAlmostEqual(s["funding"], f.amount.sum(), places=4)
        units = {a: (np.where(g.side == "nákup", 1, -1) * g.qty).sum() for a, g in t.groupby("symbol")}
        for a, q in s["units"].items():
            self.assertAlmostEqual(units[a], q, places=6)

    def test_missed_funding_is_collected_once(self):
        self.bot.step()
        self.api.clock += b.DAY - b.HOUR
        self.bot.step()
        f = self.rows("funding.csv")
        self.assertEqual(f.groupby("symbol").size().unique().tolist(), [2])        # 8:00 a 16:00
        self.bot.step()
        self.assertEqual(len(self.rows("funding.csv")), len(f))

    def test_failure_leaves_no_partial_records(self):
        self.api.marks, real = mock.Mock(side_effect=OSError("výpadek")), self.api.marks
        with self.assertRaises(OSError):
            self.bot.step()
        self.assertFalse((Path(self.box.name) / "data" / "state.json").exists())
        self.assertFalse((Path(self.box.name) / "data" / "trades.csv").exists())
        self.api.marks = real
        self.bot = self.make()
        self.assertGreater(self.bot.step()["trades"], 0)

    def test_delisted_contract_is_settled(self):
        s = self.bot.step()
        a = next(v for v in s["units"] if v != "BTCUSDT")
        self.api.gone.add(a)
        real = self.api.funding
        def funding(symbol, start, end):                # burza na zrušený kontrakt odpoví chybou 400
            if symbol in self.api.gone:
                raise b.Refused("400")
            return real(symbol, start, end)
        self.api.funding = funding
        self.api.clock += b.DAY
        s = self.bot.step()
        self.assertIn(a, s["units"])                    # první den může jít jen o krátké pozastavení
        self.api.clock += b.DAY
        s = self.bot.step()
        self.assertNotIn(a, s["units"])
        self.assertIn("zrušený kontrakt", set(self.rows("trades.csv").reason))

    def test_drawdown_stop_closes_everything(self):
        s = self.bot.step()
        s["cash"] -= 2500
        self.api.clock += b.HOUR
        s = self.bot.step()
        self.assertTrue(s["halted"])
        self.assertEqual(s["units"], {})
        self.api.clock += b.DAY
        self.assertEqual(self.bot.step()["units"], {})

    def test_stop_keeps_closing_when_book_was_thin(self):
        s = self.bot.step()
        s["cash"] -= 2500
        self.api.clock += b.HOUR
        self.api.thin = .01
        s = self.bot.step()
        self.assertTrue(s["halted"] and s["units"])
        self.api.thin = None
        self.api.clock += b.HOUR
        self.assertEqual(self.bot.step()["units"], {})

    def test_thin_book_fills_partially(self):
        self.api.thin = .01
        s = self.bot.step()
        self.assertLess(sum(abs(q) * s["marks"][a] for a, q in s["units"].items()), .1 * b.CAPITAL)

    def test_invalid_price_never_reaches_saved_state(self):
        self.bot.step()
        before = (Path(self.box.name) / "data" / "state.json").read_text()
        a = next(iter(self.bot.s["units"]))
        real = self.api.marks
        self.api.marks = lambda: real() | {a: float("inf")}
        self.api.clock += b.HOUR
        with self.assertRaises(ValueError):
            self.bot.step()
        self.assertEqual((Path(self.box.name) / "data" / "state.json").read_text(), before)

    def test_failed_funding_of_live_contract_stops_the_pass(self):
        self.bot.step()
        self.api.funding = mock.Mock(side_effect=OSError("výpadek"))
        self.api.clock += b.HOUR
        with self.assertRaises(OSError):
            self.bot.step()

    def test_short_suspension_keeps_position(self):
        s = self.bot.step()
        a, q = next(v for v in s["units"].items() if v[0] != "BTCUSDT")
        self.api.gone.add(a)
        self.api.clock += b.DAY
        self.assertEqual(self.bot.step()["units"][a], q)
        self.api.gone.clear()
        self.api.clock += b.DAY
        self.assertEqual(self.bot.step()["absent"], {})

    def test_new_model_loads_without_restart(self):
        self.bot.step()
        folder = Path(self.box.name) / "models"
        folder.mkdir()
        old = b.newest(self.bot.models, START)
        for f in self.bot.models.iterdir():
            (folder / f.name).write_bytes(f.read_bytes())
        self.bot.models = folder
        later, sooner = (b.stamp(START + k * b.DAY)[:10] for k in (1, 0))
        for day in (later, sooner):                     # zítřejší model by znal budoucnost
            (folder / f"{day}.json").write_text(json.dumps(json.loads(old.read_text(encoding="utf-8")) | {"quarter": day}), encoding="utf-8")
        self.bot.step()
        self.assertEqual(self.bot.meta["quarter"], sooner)
        self.api.clock += b.DAY
        self.bot.step()
        self.assertEqual(self.bot.meta["quarter"], later)

    def test_model_from_the_future_is_refused(self):
        with self.assertRaisesRegex(ValueError, "žádný model"):
            b.newest(self.bot.models, START - 400 * b.DAY)

    def test_control_version_runs(self):
        s = b.Bot(self.api, Path(self.box.name) / "d93", Path(self.box.name) / "r93", "93").step()
        self.assertGreater(len(s["units"]), 30)

    def test_portfolio_is_neutral_to_market(self):
        import neutral94 as v
        s = self.bot.step()
        p = b.panel(self.api, START, self.api.contracts(), self.api.spot_bases(), births=self.bot.meta["born"])
        beta = v.betas(p.close, p.universe(60, 30, 5e6))[-1]
        size = np.array([s["units"].get(a, 0) * s["marks"].get(a, 0) for a in p.symbols])
        self.assertLess(abs(size @ beta), .03 * b.CAPITAL)

    def test_damaged_state_uses_backup(self):
        s = self.bot.step()
        for bad in (b"\0" * 50, b""):
            self.bot.file.write_bytes(bad)
            again = self.make()
            self.assertEqual(again.s["units"], s["units"])
            again.save()
        self.bot.file.write_bytes(b"")
        self.bot.file.with_suffix(".bak").write_bytes(b"")
        for _ in range(2):
            with self.assertRaises(ValueError):         # raději stát než tiše založit nový účet
                self.make()

    def test_crash_after_damage_never_starts_new_account(self):
        s = self.bot.step()
        self.bot.file.write_bytes(b"")
        self.bot = self.make()
        self.api.clock += b.HOUR
        real, calls = b.os.replace, []
        def broken(x, y):
            calls.append(str(y))
            if str(y).endswith("state.json"):
                raise PermissionError("antivir")
            real(x, y)
        with mock.patch.object(b.os, "replace", broken), self.assertRaises(PermissionError):
            self.bot.step()
        self.assertEqual(self.make().s["start"], s["start"])

    def test_one_failing_book_is_retried_later(self):
        real, bad = self.api.book, "ETHUSDT"
        def book(a):
            if a == bad:
                raise OSError("503")
            return real(a)
        self.api.book = book
        s = self.bot.step()
        self.assertGreater(len(s["units"]), 30)
        self.assertEqual(list(s["retry"]), [bad])
        n, self.api.book = s["trades"], real
        self.api.clock += 300_000
        s = self.bot.step()
        self.assertEqual((s["trades"], bad in s["units"], s["retry"]), (n + 1, True, {}))

    def test_stop_holds_even_when_closing_fails(self):
        s = self.bot.step()
        s["cash"] -= 2500
        self.bot.save()
        self.api.fail = True
        self.api.clock += b.HOUR
        self.assertTrue(self.bot.step()["halted"])
        self.assertTrue(self.make().s["halted"])
        self.api.fail = False
        self.assertEqual(self.bot.step()["units"], {})

    def test_locked_table_keeps_rows_for_later(self):
        self.bot.step()
        real = Path.open
        def locked(path, mode="r", *a, **k):
            if path.name == "trades.csv" and "a" in mode:
                raise PermissionError("Excel")
            return real(path, mode, *a, **k)
        self.api.clock += b.DAY
        with mock.patch.object(Path, "open", locked):
            s = self.bot.step()
        self.assertLess(len(self.rows("trades.csv")), s["trades"])
        self.bot = self.make()
        self.api.clock += b.HOUR
        s = self.bot.step()
        self.assertEqual(len(self.rows("trades.csv")), s["trades"])
        self.assertEqual(s["pending"], [])

    def test_running_bot_writes_page_for_browser(self):
        box = Path(self.box.name)
        b.Web(self.api, box / "web", box / "web-report").step()
        text = (box / "web-report" / "portfolio.html").read_text(encoding="utf-8")
        self.assertIn("Virtuální bot 94", text)
        self.assertIn("USDT", text)
        self.assertTrue((box / "web-report" / "stav.md").exists())
        old = b.Web(self.api, box / "web", box / "web-report")
        old.s.pop("capital", None)                                                  # účet založený starší verzí programu
        old.step()
        self.assertIn("od začátku", (box / "web-report" / "portfolio.html").read_text(encoding="utf-8"))
        b.Bot(self.api, box / "cloud", box / "cloud").step()
        self.assertFalse((box / "cloud" / "portfolio.html").exists())               # v cloudu stránka nevzniká

    def test_rows_are_not_doubled_after_crash_before_final_save(self):
        self.bot.step()
        with mock.patch.object(b.Bot, "write", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.api.clock += b.DAY
            self.bot.step()
        self.bot.file.write_bytes(self.bot.file.with_suffix(".bak").read_bytes())     # stav s řádky, které už v tabulkách jsou
        self.bot = self.make()
        self.assertTrue(self.bot.s["pending"])
        self.api.clock += b.HOUR
        s = self.bot.step()
        self.assertEqual(len(self.rows("trades.csv")), s["trades"])

    def test_torn_row_does_not_freeze_report(self):
        self.bot.step()
        f = Path(self.box.name) / "data" / "equity.csv"
        with f.open("ab") as h:
            h.write(b"1790000000000,2026-09-")
        self.api.clock += b.DAY
        self.bot.step()
        self.assertIn(b.stamp(self.api.clock), (Path(self.box.name) / "report" / "stav.md").read_text(encoding="utf-8"))

    def test_start_of_hour_waits_for_funding(self):
        held = dict(self.bot.step()["units"])
        self.api.clock = START + b.DAY + 8 * b.HOUR + 60_000
        self.assertEqual(self.bot.step()["units"], held)
        self.api.clock += 120_000
        self.bot.step()
        f = self.rows("funding.csv")
        self.assertEqual({(r.symbol, r.units) for r in f.itertuples()}, set(held.items()))

    def test_zero_or_missing_mark_uses_last_price(self):
        s = self.bot.step()
        before, (a, *_), real = s["equity"], list(s["units"]), self.api.marks
        self.api.clock += b.HOUR
        self.api.marks = lambda: real() | {a: 0.0}
        self.assertAlmostEqual(self.bot.step()["equity"], before, delta=1)
        self.api.clock += b.DAY
        self.api.marks = lambda: {k: v for k, v in real().items() if k != a}
        self.assertEqual(self.bot.step()["last_day"], START + b.DAY)

    def test_age_follows_research(self):
        bases, spots = self.api.contracts(), self.api.spot_bases()
        born = START - 100 * b.DAY
        p = b.panel(self.api, START, bases, spots, births={"PEPE": born, "BTC": 0})
        self.assertEqual(p.age[-1, p.symbols.index("1000PEPEUSDT")], 100)
        self.assertEqual(p.age[-1, p.symbols.index("ETHUSDT")], 260)
        self.assertEqual(p.age[-1, p.symbols.index("BTCUSDT")], 260)

    def test_limit_stops_further_requests(self):
        calls = []
        api = b.Binance()
        api.http = type("H", (), {"get": lambda self, *a, **k: calls.append(1) or type("R", (), {"status_code": 429, "headers": {"Retry-After": "90"}})()})()
        for _ in range(3):
            with self.assertRaises(RuntimeError):
                api.now()
        self.assertEqual(len(calls), 1)
        self.assertGreater(api.quiet, time.monotonic() + 80)

    def test_blocked_location_is_reported_without_retries(self):
        calls = []
        api = b.Binance()
        api.http = type("H", (), {"get": lambda self, *a, **k: calls.append(1) or type("R", (), {"status_code": 451})()})()
        with self.assertRaisesRegex(RuntimeError, "451"):
            api.now()
        self.assertEqual(len(calls), 1)

    def test_sweep_walks_levels(self):
        self.assertEqual(b.sweep([(10., 1.), (11., 1.)], 1.5), (1.5, (10 + 5.5) / 1.5))
        self.assertEqual(b.sweep([(10., 1.)], 5.)[0], 1.)

    def test_double_positions(self):
        one = self.bot.step()
        api = Fake()
        two = b.Bot(api, Path(self.box.name) / "data2", Path(self.box.name) / "report2", "94x2")
        s = two.step()
        gross = lambda q: sum(abs(u) * q["marks"][a] for a, u in q["units"].items()) / q["equity"]
        self.assertAlmostEqual(gross(s) / gross(one), 2, 1)
        self.assertAlmostEqual(two.stop, 2 * b.STOP)
        s["cash"] -= 2500                                   # propad 25 % ještě ochranu nespustí
        two.save()
        api.clock += b.HOUR
        self.assertFalse(two.step()["halted"])

    def test_small_account(self):
        with mock.patch.dict(b.VERSIONS, {"97EU100": b.VERSIONS["94"]}), mock.patch.dict(b.RISK, {"97EU100": (1.0, b.STOP)}):
            api = Fake()
            api.allow = lambda symbols, day: True
            real = api.contracts
            api.contracts = lambda: {a: dict(c, step=.01, minimum=0.0) for a, c in real().items()}
            bot = b.Bot(api, Path(self.box.name) / "small", Path(self.box.name) / "small-report", "97EU100")
            s = bot.step()
        gross = sum(abs(q) * s["marks"][a] for a, q in s["units"].items())
        self.assertEqual(s["capital"], 100.0)
        self.assertTrue(20 < gross <= 101, gross)           # velikost pozic podle malého kapitálu
        count = np.array([q / .01 for q in s["units"].values()])
        np.testing.assert_allclose(count, np.round(count), atol=1e-6)                # celé kusy
        import obchod
        x = json.loads(next((Path(self.box.name) / "small" / "decisions").glob("*.json")).read_text(encoding="utf-8"))
        self.assertEqual(set(x["risk"]), set(x["weights"]))
        names = {a: "PF_" + a for a in x["weights"]}        # program pro pokyny dojde ze zapsaného rozhodnutí ke stejným kusům
        units = obchod.whole(obchod.translate(x["weights"], names), 100.0, {}, {names[a]: (v, True) for a, v in api.marks().items() if a in names},
                             {k: dict(lot=.01, tick=.01) for k in names.values()}, {names[a]: r for a, r in x["risk"].items()})
        for a in x["weights"]:
            if units[names[a]] and abs(units[names[a]]) * api.marks()[a] > .11:
                self.assertAlmostEqual(units[names[a]], s["units"].get(a, 0.0), 6, a)
        trades = b.pd.read_csv(Path(self.box.name) / "small" / "trades.csv")
        self.assertGreaterEqual(trades.value.min(), .099)   # hranice 0,1 % účtu, ne 10 USDT
        self.assertIn("Výsledek od začátku | -0,", (Path(self.box.name) / "small-report" / "stav.md").read_text(encoding="utf-8"))

    def test_model_hash_guards(self):
        file = b.newest(self.bot.models, START)
        meta, m = b.models(file, [40, 60, 80, 100])
        self.assertEqual(sorted(b.models(file, [60])[1]), [60])         # kontrolní verze 93
        with self.assertRaises(ValueError):
            b.models(file, [50, 60])
        self.assertEqual(sum(map(len, m.values())), len(meta["files"]))
        self.assertEqual(m[60][0].num_feature(), len(meta["features"]) + meta["context"])
        plan, folder = b.VERSIONS["97"]                 # jeden model pro všechny koše
        meta97, m97 = b.models(b.newest(folder, START), [40, 60, 80, 100])
        self.assertEqual((sorted(m97), len(meta97["files"])), ([40, 60, 80, 100], 3))
        self.assertIs(m97[40][0], m97[100][0])
        folder = Path(self.box.name) / "bad"
        folder.mkdir()
        for f in self.bot.models.iterdir():
            (folder / f.name).write_bytes(f.read_bytes())
        broken = folder / meta["files"]["60-1"]["name"]
        broken.write_bytes(broken.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "otisku"):
            b.models(folder / file.name, [40, 60, 80, 100])


if __name__ == "__main__":
    unittest.main()
