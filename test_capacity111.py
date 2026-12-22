import unittest
from test_fills93 import market
import capacity111 as study
from capacity111 import z


class Capacity(unittest.TestCase):
    def test_partial_and_late_exit(self):
        book=market((21,100,500,0),(81,105,250,1),(90,110,250,1))
        small=z.checked(book,20,125,z.RULES["normal"])
        large=z.checked(book,20,2000,z.RULES["normal"])
        self.assertEqual(small.last,81)
        self.assertEqual(large.last,90)
        self.assertEqual(large.qty,5)
        self.assertLess(large.paid,510)
        self.assertLess(large.paid,16*small.paid)
        with self.assertRaises(ValueError):
            z.checked(book,20,2100,z.RULES["normal"])

    def test_stop_halts_and_keeps_remaining_dates(self):
        days=["2026-03-01","2026-03-02"]
        events={d:dict(signal=dict(immediate=20,asset="BTC")) for d in days}
        book=market((21,100,3000,0),(23,80,3000,1),risk=21)
        def fetch(day,t,cap,sc):
            return z.checked(book,t,cap,z.RULES[sc])
        account=z.replay(events,fetch,2000,"normal")
        self.assertEqual(account.halt,"drawdown 2026-03-01")
        self.assertEqual(account.daily[days[1]],0)
        self.assertEqual(len(account.orders),1)
        self.assertEqual(study.verify(events,{("2000","normal","standard"):account}),1)

    def test_combined_stress(self):
        book=market((21,100,3000,0),(23,100,3000,0),(81,105,3000,1),(83,110,3000,1))
        trade=z.checked(book,20,2000,z.RULES["combined_stress"])
        self.assertEqual(trade.first,23)
        self.assertEqual(trade.qty,15)
        self.assertEqual(trade.last,83)
        self.assertAlmostEqual(trade.slip,.0015*(1500+1650))
        self.assertAlmostEqual(trade.gross,150)

    def test_residual_not_marked_as_cash(self):
        book=market((21,100,5000,0),(81,100,100,1))
        tx=z.checked(book,20,2000,z.RULES["normal"])
        self.assertGreater(tx.left,18)
        self.assertEqual(tx.last,1439)
        self.assertLess(tx.net,-1900)
        self.assertEqual(tx.net,tx.marks[-1])
