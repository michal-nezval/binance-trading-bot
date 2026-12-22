import unittest
import numpy as np
from test_fills93 import market
import repeat144 as b
import stream144 as s
import fills141 as simulator
from repeat144 import e


class Repeat(unittest.TestCase):
    day="2026-03-01"

    def test_new_crossing(self):
        raw=np.full((1440,8,8),100.)
        raw[[19,24,39],:4,3]=95
        self.assertEqual(s.stream(raw,15),[(20,"BTC",True),(25,"BTC",False)])
        raw[39,:,3]=90
        # XRP falls from 100 while BTC's prior mark is 95.
        self.assertEqual(s.stream(raw,15)[-1],(40,"XRP",True))

    def test_tied_clocks(self):
        rows=[(65,"fast","ETH",True,True),(65,"slow","BTC",True,True),
              (70,"fast","BTC",False,False),(80,"slow","BTC",True,False)]
        self.assertEqual(b.candidates(rows,"both_once"),[(65,"fast","ETH")])
        self.assertEqual(b.candidates(rows,"both_fresh"),[(65,"fast","ETH"),(80,"slow","BTC")])
        self.assertEqual(len(b.candidates(rows,"both_all")),3)

    def simulate(self,book,times,rule):
        def fetch(d,t,origin,k,cap,sc,name):
            return simulator.checked(book,cap,e.RULES[sc],name,(d,t,k),{},None)
        events={self.day:[(t,"fast","BTC",t-5 not in times,t==times[0]) for t in times]}
        acc=b.replay([self.day],events,fetch,rule+"_ten","normal")
        extra=b.verify(acc,[self.day],events)
        return acc,extra

    def test_last_print_locks_same_minute(self):
        book=market((21,100,1000,0),(31,101,1,1),(35,101,1000,1),(36,100,1000,0),
                    (41,100,1000,0),(51,102,1000,1))
        acc,extra=self.simulate(book,[20,35,40],"fast_all")
        self.assertEqual([o[1] for o in acc.orders],[20,40])
        self.assertEqual(extra["repeat_days"],1)
        self.assertEqual(extra["repeats"],1)
        acc,_=self.simulate(book,[20,35,40],"fast_fresh")
        self.assertEqual([o[1] for o in acc.orders],[20])

    def test_unfilled_and_second_chance(self):
        book=market((26,100,1000,0),(36,101,1000,1))
        acc,extra=self.simulate(book,[20,25],"fast_all")
        self.assertEqual((len(acc.orders),len(acc.ledger),extra["repeats"]),(2,1,0))
        first,_=self.simulate(book,[20,25],"fast_first")
        self.assertEqual(len(first.ledger),0)

    def test_halt_inside_day(self):
        book=market((21,100,1000,0),(31,50,1000,1),(41,100,1000,0),(51,100,1000,1))
        acc,_=self.simulate(book,[20,40],"fast_all")
        self.assertEqual(acc.halt,"drawdown "+self.day)
        self.assertEqual(len(acc.orders),1)
