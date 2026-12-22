import unittest
import numpy as np
import breakout100 as b
import simulate100 as s
from test_fills93 import market


class Breakout(unittest.TestCase):
    def test_exits_and_late_clock(self):
        x=market((1,100,500,0),(241,102,500,1),(1171,100,500,0),(1411,103,500,1))
        for i in (0,b.K-1):
            trade=s.q.order(x,i,125.,"normal",s.hold,False)
            self.assertEqual(trade.trigger,5*i+240)
            self.assertEqual(trade.last,5*i+241)
            self.assertGreater(trade.net,0.)
        x.close[23]=96.
        trade=s.q.order(x,0,125.,"normal",s.hold,False)
        self.assertEqual(trade.trigger,24)
        self.assertEqual(trade.last,241)
        self.assertEqual(trade.reason,"risk")

    def test_missed_selected_reference(self):
        x=market((2,100,500,0))
        score=np.zeros((b.o.N,b.W))
        score[0,0]=4.
        score[0,1]=5.
        rows={("day",0,b.m.ASSETS[1]):dict(multiple="5",finish="-1",selected="0")}
        s.verify_reference(score,"day",lambda _:x,rows)
        self.assertFalse(rows)

    def test_strict_high_and_first_episode(self):
        x=np.tile([101.,100.,5000.],(320,1))
        x[300]=[102.,101.,15000.]
        self.assertEqual(b.ratios(x)[300],0)
        x[300]=[102.,102.,15000.]
        x[312]=[103.,103.,20000.]
        score=b.ratios(x)
        self.assertEqual(score[300],3.)
        self.assertEqual(score[312],0)
        x[312]=x[0]
        x[313]=[103.,103.,20000.]
        self.assertGreater(b.ratios(x)[313],3.)

    def test_prior_bar_exclusion_and_future_shock(self):
        x=np.tile([105.,100.,10000.],(340,1))
        x[11,0]=9999.
        x[300]=[900.,106.,30000.]
        self.assertEqual(b.ratios(x)[300],3.)
        x[301:]=[1000.,800.,9e9]
        self.assertEqual(b.ratios(x)[300],3.)
        x[12,0]=106.
        self.assertEqual(b.ratios(x)[300],0)

    def test_no_turnover_and_floor(self):
        x=np.tile([101.,100.,0.],(301,1))
        x[-1]=[103.,102.,40000.]
        self.assertEqual(b.ratios(x)[-1],0.)
        x[:-1,2]=1000.
        x[-1,2]=12499.
        self.assertEqual(b.ratios(x)[-1],0.)
        x[-1,2]=12500.
        self.assertAlmostEqual(b.ratios(x)[-1],12.5)
