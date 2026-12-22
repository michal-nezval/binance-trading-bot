import unittest
from test_fills93 import market
import portfolio142 as b
from markets142 import e,m,simulator


class Portfolio(unittest.TestCase):
    days=("2025-03-01","2025-03-02")
    event=dict(rank=m.ASSETS[:4],minute=20)

    def play(self,books,n=1,arm="four_hour"):
        def fetch(d,k,cap,sc,name):
            if k not in books:
                return None
            return simulator.checked(books[k],cap,e.RULES[sc],name,(d,20,k),{},None)
        days=self.days[:n]
        return b.replay(days,dict.fromkeys(days,self.event),fetch,arm,"normal")

    def test_idle_budget(self):
        book=market((21,100,3000,0),(81,105,3000,1))
        four=self.play({"BTC":book})
        one=self.play({"BTC":book},arm="one_hour")
        self.assertEqual(len(four.orders),4)
        self.assertEqual(four.ledger[0][-1].paid,500)
        self.assertEqual(one.ledger[0][-1].paid,2000)

    def test_synchronous_marks_and_proceeds(self):
        a=market((21,100,1000,0),(81,104,2000,1))
        c=market((21,100,1000,0),(83,96,2000,1))
        c.close[81:83]=96.
        acc=self.play({"BTC":a,"ETH":c})
        profit,loss=[v[-1] for v in acc.ledger]
        self.assertEqual((profit.last,loss.last),(81,83))
        self.assertAlmostEqual(acc.cash,10000+profit.net+loss.net)
        self.assertLess(acc.drawdown,.001)
        self.assertLess(loss.net,-15.)

    def test_aggregate_halt_prevents_next_day(self):
        book=market((21,100,1000,0),(81,88,1000,1))
        acc=self.play(dict.fromkeys(m.ASSETS[:4],book),2)
        self.assertEqual(acc.halt,"drawdown "+self.days[0])
        self.assertEqual(len(acc.orders),4)
        self.assertEqual(acc.daily[self.days[1]],0.)

    def test_reduced_after_loss_and_no_duplicate(self):
        book=market((21,100,1000,0),(81,98,1000,1))
        acc=self.play({"BTC":book},2)
        self.assertAlmostEqual(acc.orders[4][6],(10000+acc.daily[self.days[0]])*.05)
        with self.assertRaises(ValueError):
            b.apply(acc,"d",dict(rank=["BTC"]*4),None)
