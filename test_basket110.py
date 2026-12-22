import unittest
import numpy as np
from test_fills93 import market
import panel110 as p
import basket110 as b
import exposure110 as e
from basket110 import m,o,q


class Basket(unittest.TestCase):
    def setUp(self):
        self.day="2024-09-11"
        self.ev=dict(rank=list(m.ASSETS[:4]),minute=20)

    def test_select_known_endpoints(self):
        x=np.full((20,8,8),100.)
        x[-1,:6,3]=[95,90,93,95,96,97]
        x[:5,1,5]=0
        ranks,drops=p.cohort(x)
        self.assertEqual(ranks,[m.ASSETS[k] for k in (2,0,3,4,5)])
        self.assertAlmostEqual(drops[1],-.1)
        x[-5:,3:7,5]=0
        with self.assertRaises(ValueError):
            p.cohort(x)

    def test_quarterly_control_matches_counts(self):
        days=p.s.dates("2024-09-01","2024-10-04")
        observed=[(days[0],"BTC"),(days[1],"BTC"),(days[2],"ETH"),(days[-1],"ADA")]
        rows=[dict(day=d,asset=k,net=3 if k==winner else 0,rank=int(k==winner))
              for d,winner in observed for k in m.ASSETS]
        result=e.matched(days,rows)
        self.assertEqual(result["chosen"],12)
        self.assertEqual(result["matched"],8)
        self.assertEqual(result["unchanged"],1)

    def test_split_no_redistribution(self):
        def fetch(day,asset,cap,scenario):
            if asset==m.ASSETS[2]:
                return None
            return b.checked(market((21,100,500,0),(81,105,500,1)),20,cap,scenario)
        acc=q.Account("four","normal")
        b.execute(acc,self.day,self.ev,fetch)
        self.assertEqual(len(acc.orders),4)
        self.assertEqual(len(acc.ledger),3)
        self.assertEqual(sum(row[6] for row in acc.orders),125)
        self.assertAlmostEqual(sum(row[-1].paid for row in acc.ledger),93.75)
        self.assertAlmostEqual(acc.daily[self.day],sum(row[-1].net for row in acc.ledger))

    def test_unclosed_leg_stops_whole_account(self):
        def fetch(day,asset,cap,scenario):
            return b.checked(market((21,100,500,0)),20,cap,scenario) if asset=="BTC" else None
        acc=q.Account("all","normal")
        b.execute(acc,self.day,self.ev,fetch)
        b.execute(acc,"2024-09-12",self.ev,fetch)
        self.assertEqual(len(acc.orders),8)
        self.assertTrue(acc.halt.startswith("inventory"))
        self.assertAlmostEqual(acc.cash,10000-125/8)

    def test_compact_tape_slow_sale(self):
        book=market((0,100,900,0),(21,100,900,0),(23,100,900,0),
                    (24,107,900,1),(82,90,900,1),(90,110,5,1),(1439,108,500,1))
        cut=p.window(book,20)
        cut.sell=p.r.tape.t.Cumulative(vars(cut.sell),"")
        cut.buy=p.r.tape.t.Cumulative(vars(cut.buy),"")
        for sc in o.SCENARIOS:
            for cap in (125.,125/4.,125/8.):
                x=b.checked(book,20,cap,sc)
                y=b.checked(cut,20,cap,sc)
                self.assertEqual((x.net,x.last),(y.net,y.last))
                np.testing.assert_array_equal(x.marks,y.marks)
