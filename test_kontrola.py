import json, tempfile, unittest
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace

if not all(map(find_spec, ("pandas", "requests"))):
    raise unittest.SkipTest("Potřebuje knihovny z requirements94.txt")
import pandas as pd
import kontrola as k

DAY = 86_400_000
START = int(pd.Timestamp("2026-12-23", tz="UTC").timestamp() * 1000)
CLOUD = {"BTCUSDT": .04, "ETHUSDT": -.05, "XRPUSDT": .01}


def csv(rows):
    return pd.DataFrame(rows).to_csv(index=False)


def trades(slip, value=100.0):
    return csv([dict(time=START + 60_000 * i, symbol="BTCUSDT", side="nákup", value=value, slip_bp=slip) for i in range(3)] + [dict(time=START + DAY + 60_000, symbol="X", side="nákup", value=9e9, slip_bp=999)])


def equity(end, first=100.0):
    return csv([dict(time=START - 60_000, equity=first), dict(time=START + DAY // 2, equity=first * 1.5), dict(time=START + DAY - 60_000, equity=end), dict(time=START + 2 * DAY, equity=1.0)])


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        box = Path(self.tmp.name)
        self.bot = SimpleNamespace(data=box / "data", report=box / "report", version="94")
        (self.bot.data / "decisions").mkdir(parents=True)
        self.bot.report.mkdir()
        self.decide(CLOUD)
        (self.bot.data / "trades.csv").write_text(trades(3.0), encoding="utf-8")
        (self.bot.data / "equity.csv").write_text(equity(101.0), encoding="utf-8")
        self.files, self.asked = {"decisions/2026-12-23.json": json.dumps(dict(weights=CLOUD)), "trades.csv": trades(5.0), "equity.csv": equity(100.8)}, []

    def decide(self, weights, day="2026-12-23"):
        (self.bot.data / "decisions" / f"{day}.json").write_text(json.dumps(dict(weights=weights)), encoding="utf-8")

    def ask(self, version, name):
        self.asked.append(name)
        return self.files.get(name)

    def test_same_targets_are_fine(self):
        text = k.check(self.bot, self.ask, lambda: 0)
        self.assertIn("liší o 0,0 %, v pořádku. Skutečný skluz 3,0 bodu, předpoklad 5,0", text)
        r = json.loads((self.bot.data / "kontrola.json").read_text())["2026-12-23"]
        self.assertEqual((r["obchodu"], r["vynos"], r["vynos_cloud"]), (3, .01, .008))      # další den se do výsledku nepočítá
        self.assertIn("| 2026-12-23 | 0,0 % | ano | 3,0 | 5,0 | 1,00 % | 0,80 % |", (self.bot.report / "kontrola.md").read_text(encoding="utf-8"))

    def test_different_targets_are_reported(self):
        self.decide(CLOUD | {"ETHUSDT": -.03, "SOLUSDT": .02})
        self.assertIn("liší o 40,0 %, to je moc", k.check(self.bot, self.ask, lambda: 0))
        self.assertIn("NE: ", (self.bot.report / "kontrola.md").read_text(encoding="utf-8"))

    def test_asks_once_an_hour_and_never_twice_for_a_day(self):
        now = [0]
        for step in (0, 60, 3599):
            now[0] = step
            k.check(self.bot, self.ask, lambda: now[0])
        self.assertEqual(self.asked.count("decisions/2026-12-23.json"), 1)
        self.decide(CLOUD, "2026-12-24")                    # nový den v cloudu ještě není
        now[0] = 3700
        self.assertIn("23. 12.", k.check(self.bot, self.ask, lambda: now[0]))
        self.assertEqual(self.asked[-1], "decisions/2026-12-24.json")
        self.assertEqual(self.asked.count("decisions/2026-12-23.json"), 1)

    def test_trouble_never_reaches_the_bot(self):
        def broken(*a):
            raise k.requests.ConnectionError("bez sítě")
        self.assertEqual(k.check(self.bot, broken, lambda: 0), "")
        self.files["decisions/2026-12-23.json"] = "{nedopsané"
        self.bot.asked = -9999
        self.assertEqual(k.check(self.bot, self.ask, lambda: 0), "")
        (self.bot.data / "kontrola.json").write_text("{", encoding="utf-8")
        self.files["decisions/2026-12-23.json"] = json.dumps(dict(weights=CLOUD))
        self.files.pop("trades.csv"), self.files.pop("equity.csv")
        self.bot.asked = -9999
        self.assertIn("v pořádku.", k.check(self.bot, self.ask, lambda: 0))       # bez obchodů v cloudu se porovnají jen cíle


if __name__ == "__main__":
    unittest.main()
