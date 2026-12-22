import unittest
import numpy as np
import source145 as s
import signals145 as g
import score145 as z


class Transfer(unittest.TestCase):
    def test_selection_not_return(self):
        rows=[dict(asset=asset,turnover=float(j),status="eligible") for j,asset in enumerate(s.POOL)]
        rows[-1]["status"]="partial"
        rows[-2]["status"]="unavailable"
        rows[13]["turnover"]=rows[12]["turnover"]
        self.assertEqual(s.choose(rows)[:2],sorted(s.POOL[12:14]))
        self.assertEqual(set(s.choose(rows)),set(s.POOL[6:14]))
        with self.assertRaises(ValueError):
            s.choose(rows[:7])

    def test_offline_archive_guard(self):
        with self.assertRaises(ValueError):
            s.fetch("BTC",s.RANK,"1m")
        with self.assertRaises(ValueError):
            s.fetch(s.POOL[0],"2025-06-30","trades")

    def test_no_later_substitution(self):
        d=s.DAYS[0]
        events={d:dict(new=(75,"AVAX"),original=(75,"BTC"))}
        self.assertEqual(z.calendar(events,"either")[d]["signal"]["asset"],"BTC")
        events[d]["new"]=(70,"AVAX")
        self.assertEqual(z.calendar(events,"either")[d]["signal"]["asset"],"AVAX")
        self.assertIsNone(z.calendar(events,"new")[s.DAYS[-1]]["signal"])

    def test_event_depends_only_on_new_basket(self):
        raw=np.full((1440,8,8),100.)
        raw[19,:4,3]=97.
        raw[19,1,3]=96.
        self.assertIsNone(g.independent(raw[:19]))
        self.assertEqual(g.independent(raw[:20]),(20,1))
        raw[20:,:,3]=80.
        self.assertEqual(g.independent(raw),(20,1))
        self.assertEqual(g.prior.f.first(raw,3,15),(20,1))
