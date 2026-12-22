import json, tempfile, unittest
from importlib.util import find_spec
from pathlib import Path
from xml.etree import ElementTree
import numpy as np
import pandas as pd

if not all(map(find_spec, ("numba", "requests", "lightgbm"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import prehled94 as p


class OverviewTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.box = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def account(self, name, values, start="2026-12-23"):
        folder = self.box / name
        folder.mkdir()
        at = [pd.Timestamp(start) + pd.Timedelta(days=i, hours=23) for i in range(len(values))]
        ms = [int(t.tz_localize("UTC").timestamp() * 1000) for t in at]
        pd.DataFrame(dict(time=ms, equity=values, btc=np.linspace(100, 90, len(values)))).to_csv(folder / "equity.csv", index=False)
        pd.DataFrame(dict(time=ms[:1], value=[1.0], slip_bp=[1.0])).to_csv(folder / "trades.csv", index=False)
        (folder / "state.json").write_text(json.dumps(dict(trades=1234, units={})))

    def test_page_and_chart(self):
        self.account("94", [10_100.0, 9_900.0, 10_200.0])
        self.account("99", [10_100.0, 9_900.0, 10_200.0])
        self.account("97", [10_000.0, 10_050.0])
        data = p.load(self.box)
        text = p.page(data).replace("\u00a0", " ")
        self.assertIn("10 200,00 | +2,00 % | 1,98 % | 1 234", text)
        self.assertIn("97 má zpoždění", text)
        self.assertIn("99 je zatím shodný", text)
        self.assertIn("−10,00 %", text)
        root = ElementTree.fromstring(p.chart(data))
        self.assertEqual(len([e for e in root if e.tag.endswith("path")]), 3)

    def test_watched_portfolio(self):
        self.account("94", [10_000.0, 10_100.0])
        folder = self.box / "97EU100"
        self.account("97EU100", [101.0, 99.0])
        (folder / "state.json").write_text(json.dumps(dict(trades=3, capital=100.0, units=dict(AUSDT=2.0, BUSDT=-1.0), marks=dict(AUSDT=5.0, BUSDT=4.0), entry=dict(AUSDT=4.0, BUSDT=3.0))))
        pd.DataFrame(dict(time=[1, 2, 3], utc=["2026-12-23 00:03", "2026-12-24 00:03", "2026-12-24 00:03"], symbol=["AUSDT", "AUSDT", "BUSDT"], side=["nákup", "nákup", "prodej"], value=[1.0, 2.0, 4.0], slip_bp=[1.0] * 3)).to_csv(folder / "trades.csv", index=False)
        data = p.load(self.box)
        self.assertIn("| 99,00 | −1,00 % |", p.page(data).replace("\u00a0", " "))
        text = p.portfolio(folder)
        self.assertIn("| A | 10,00 | 2,00 | B | 4,00 | −1,00 |", text)
        self.assertIn("Poslední obchody 24. 12. 2026: 2, dohromady za 6,00 USD. Největší: prodej B za 4,00, nákup A za 2,00.", text)

    def test_first_day_and_flat_account(self):
        self.account("94", [10_000.0])
        self.assertNotIn("vyvoj.svg", p.page(p.load(self.box)))
        self.account("93", [10_000.0, 10_000.0])
        ElementTree.fromstring(p.chart(p.load(self.box)))   # stojící účet nesmí graf rozbít

    def test_nothing_yet(self):
        self.assertEqual(p.load(self.box), {})


if __name__ == "__main__":
    unittest.main()
