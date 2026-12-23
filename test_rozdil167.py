import io, unittest, zipfile
from importlib.util import find_spec
from unittest import mock

if not all(map(find_spec, ("pandas", "requests"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import numpy as np
import pandas as pd
import rozdil167 as r

DAYS = pd.date_range("2026-11-20", "2026-12-31")            # 24. 12. je čtvrtek, 28. 12. pondělí
T = pd.Timestamp


def flat(rate, usd=5e6, drift=0.0):
    return pd.DataFrame(dict(price=100.0 * (1 + drift) ** np.arange(len(DAYS)), usd=usd, rate=rate / 365), DAYS)


def fresh(**held):
    return dict(start="2026-12-24", day=None, equity=r.CAPITAL, held=held, gap={}, funding=0.0, basis=0.0, costs=0.0, trades=0, rows=[])


class RuleTest(unittest.TestCase):
    def test_long_goes_to_the_lowest_rate_and_short_to_the_highest(self):
        got = r.choose({}, dict(A=dict(kraken=-.05, okx=.10, bitstamp=.30), B=dict(okx=.11, kraken=.09), C=dict(okx=.5)))
        self.assertEqual(got, dict(A=["kraken", "bitstamp"]))                       # B má malý rozdíl, C je jen na jedné burze

    def test_held_pair_keeps_its_exchanges(self):
        rates = dict(A=dict(kraken=-.05, okx=.10, bitstamp=.30))
        self.assertEqual(r.choose(dict(A=["kraken", "okx"]), rates), dict(A=["kraken", "okx"]))
        self.assertEqual(r.choose(dict(A=["okx", "kraken"]), rates), dict(A=["kraken", "bitstamp"]))      # vlastní dvojice prodělává, bere se nová

    def test_offers_need_turnover_spread_and_history(self):
        young = flat(.1)
        young.loc[young.index < "2026-12-18", "rate"] = np.nan
        tables = {("okx", "A"): flat(.1), ("kraken", "A"): flat(.0, usd=5e4), ("bitstamp", "A"): flat(.2), ("gemini", "A"): young}
        got = r.offers(tables, {("okx", "A"): .0002, ("kraken", "A"): .0002, ("bitstamp", "A"): .002, ("gemini", "A"): .0002}, T("2026-12-24"))
        self.assertEqual(list(got["A"]), ["okx"])
        self.assertAlmostEqual(got["A"]["okx"], .1)

    def test_account_collects_and_pays_once(self):
        tables, spread = {("okx", "A"): flat(.11), ("onetrading", "A"): flat(-.07)}, {("okx", "A"): .0001, ("onetrading", "A"): .0003}
        s = r.advance(fresh(), tables, spread, T("2026-12-31"))
        self.assertEqual((s["held"], s["day"], s["trades"]), (dict(A=["onetrading", "okx"]), "2026-12-30", 2))
        self.assertAlmostEqual(s["costs"], 100 * .2 * (.0005 + .0020 + .0001 + .0003), 6)
        self.assertAlmostEqual(s["funding"], 7 * 100 * .2 * .18 / 365, 3)
        self.assertAlmostEqual(s["equity"], 100 + s["funding"] + s["basis"] - s["costs"], 6)
        self.assertEqual(len(r.advance(s, tables, spread, T("2026-12-31"))["rows"]), 7)
        self.assertIn("| A | One Trading | OKX | 18,0 % |", r.report(s))

    def test_removed_contract_is_closed_with_a_penalty(self):
        s = fresh(A=["okx", "bitstamp"])
        s["day"] = "2026-12-24"
        s = r.advance(s, {("okx", "A"): flat(.0)}, {("okx", "A"): .0001}, T("2026-12-26"))
        self.assertEqual((s["held"], s["trades"]), ({}, 2))
        self.assertAlmostEqual(s["costs"], 100 * .2 * (.0005 + .0005 + .0001 + r.GONE), 6)

    def test_price_gap_counts(self):
        s = r.advance(fresh(), {("okx", "A"): flat(.11), ("kraken", "A"): flat(-.07, drift=.01)}, {("okx", "A"): .0001, ("kraken", "A"): .0001}, T("2026-12-25"))
        self.assertAlmostEqual(s["basis"], 100 * .2 * .01, 6)


class DataTest(unittest.TestCase):
    def test_gemini_report_is_an_amount_per_coin(self):
        cell = lambda k, i, v: f'<c r="{k}{i}" t="inlineStr"><is><t>{v}</t></is></c>'
        row = lambda i, *v: f'<row r="{i}">' + "".join(cell(k, i, x) for k, x in zip("ABCD", v)) + "</row>"
        day = (T("2026-12-24 05:00") - T("1899-12-30")) / pd.Timedelta(days=1)
        xml = row(1, "Symbol", "FundingDateTime", "Amount", "Is Realized ?") + row(2, "BTCUSDCPERP", day, "4.5", "true") + row(3, "BTCUSDCPERP", day, "0", "true") + row(4, "BTCUSDCPERP", day + 1 / 24, "9", "false")
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as z:
            z.writestr("xl/worksheets/sheet1.xml", f"<sheetData>{xml}</sheetData>")
        self.assertEqual(r.report_rows(data.getvalue()), {T("2026-12-24 05:00"): 4.5})         # prázdný dvojník ani odhad se nepočítá

    def test_day_table_does_not_look_ahead(self):
        x = r.table({T("2026-12-24 00:00"): .1, T("2026-12-24 08:00"): .2, T("2026-12-25 00:00"): .3}, [(T("2026-12-23"), 50.0, 7.0)], DAYS)
        self.assertEqual((x.price[T("2026-12-24")], x.usd[T("2026-12-24")]), (50.0, 7.0))       # závěr 23. 12. je cena v 0:00 24. 12.
        self.assertAlmostEqual(x.rate[T("2026-12-23")], .1)
        self.assertAlmostEqual(x.rate[T("2026-12-24")], .5)

    def test_unreachable_exchange_is_skipped_unless_used(self):
        good = lambda v: (lambda: {"A": (v, .0001, np.inf)}, lambda s, first: s)
        def broken():
            raise OSError("nedostupná")
        with mock.patch.object(r, "VENUES", dict(okx=good("o"), kraken=good("k"), gemini=(broken, None))), mock.patch("builtins.print"):
            self.assertEqual(r.collect({}, None)[0], {("okx", "A"): "o", ("kraken", "A"): "k"})
            with self.assertRaises(OSError):
                r.collect({"A": ["okx", "gemini"]}, None)

    def test_stocks_are_left_out(self):
        both = lambda v: (lambda: {"BTC": (v, .0001, np.inf), "TSLA": (v, .0001, np.inf)}, lambda s, first: s)
        only = (lambda: {"BTC": ("o", .0001, np.inf)}, lambda s, first: s)
        with mock.patch.object(r, "VENUES", dict(kraken=both("k"), onetrading=both("t"), okx=only)):
            self.assertEqual({c for _, c in r.collect({}, None)[0]}, {"BTC"})


if __name__ == "__main__":
    unittest.main()
