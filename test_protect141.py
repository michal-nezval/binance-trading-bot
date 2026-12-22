import unittest
from test_fills93 import market
import protect141 as p
from protect141 import e,MIN,SEC


class Protection(unittest.TestCase):
    key=("2026-08-22",20,"SOL")
    rule=e.RULES["normal"]

    def base(self,book):
        return e.checked(book,500,self.rule,"hour",self.key,{},None)

    def test_exact_capacity_in_first_print(self):
        book=market((21,13.747,.38,0),(81,13.525,.38,1),(82,13.525,.73,1))
        book.close.fill(13.6)
        tx=p.check.checked(book,500,self.rule,"hour",self.key,{},None)
        self.assertEqual(tx.qty,.0038)
        self.assertEqual(tx.sell_last,81*MIN)
        _,_,times,_=p.check.take(book.sell,81*MIN,83*MIN,.0038000000000000004,.01)
        self.assertEqual(times,[81*MIN])
        _,_,times,_=p.check.take(book.sell,81*MIN,83*MIN,.0038000001,.01)
        self.assertEqual(times,[81*MIN,82*MIN])

    def test_intra_minute_and_partial_exit(self):
        book=market((21,100,1000,0),(21.5,91,100,1),(24,97,5,1),(24,92,100,1),
                    (24+4/60,91,5000,1),(24+5/60,96,10,1),(26,95,900,1),(81,105,1000,1))
        base=self.base(book)
        first=p.breach(book.sell,base)
        self.assertEqual(first,24*MIN)
        tx,meta=p.simulate(book,base,self.rule,first,"tick5")
        self.assertEqual(tx.sell_first,24*MIN+5*SEC)
        self.assertEqual(tx.sell_last,26*MIN)
        self.assertEqual(tx.left,0)
        self.assertLess(tx.net,0)
        self.assertGreater(base.net,0)
        self.assertEqual(meta[-1],1)
        self.assertEqual(p.schedule(base,first,"close5"),(80*MIN,81*MIN))
        self.assertEqual(p.schedule(base,first,"tick_default"),(24*MIN,25*MIN))

    def test_close_at_buy_end(self):
        book=market((21,100,1000,0),(21.5,90,100,1),(22.5,96,1000,1),(23,98,1000,1),risk=21)
        base=self.base(book)
        self.assertIsNone(p.breach(book.sell,base))
        tx,meta=p.simulate(book,base,self.rule,None,"tick5")
        self.assertEqual(tx.sell_first,22*MIN+30*SEC)
        self.assertEqual(meta[:2],(22*MIN,22*MIN+5*SEC))
        self.assertLess(tx.net,base.net)

    def test_no_late_retroactive_stop(self):
        book=market((21,100,1000,0),(80,89,10,1),(81,101,1000,1))
        base=self.base(book)
        self.assertIsNone(p.breach(book.sell,base))
        for arm in p.ARMS:
            self.assertIs(p.simulate(book,base,self.rule,None,arm)[0],base)
        with self.assertRaises(ValueError):
            p.schedule(base,80*MIN,"tick5")

    def test_no_liquidity_after_trigger(self):
        book=market((21,100,1000,0),(22,96,1000,1))
        base=self.base(book)
        first=p.breach(book.sell,base)
        tx,_=p.simulate(book,base,self.rule,first,"tick1")
        self.assertEqual(tx.left,tx.qty)
        self.assertEqual((tx.sell_first,tx.sell_last,tx.last),(-1,-1,1439))
        self.assertEqual(tx.net,-tx.paid)
