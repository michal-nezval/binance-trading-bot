import unittest

import numpy as np

from breadth_break import BTC,N,detect,trade
from breadth_check import first


class BreakoutTest(unittest.TestCase):
    def setUp(self):
        self.bars=np.tile([100.,101.,99.,100.,1000.,100000.,10.,50000.],(8,N,1))
        self.bars[BTC,64,1:4]=102.,99.,102.
        self.bars[:5,64,6]=11
        self.bars[:4,64,5]+=1000

    def test_strict_and_completed(self):
        self.assertEqual(list(detect(self.bars)),[("price",65,5,4),("trades",65,5,4)])
        self.bars[0,0,6]=11
        self.assertEqual(list(detect(self.bars)),[("price",65,4,4)])
        self.bars[BTC,0,1]=102.
        self.assertEqual(list(detect(self.bars)),[])

    def test_future_cannot_change_existing_trigger(self):
        self.bars[:,65:,6]=10000
        self.bars[BTC,65:,1:4]=999.,99.,500.
        self.assertEqual(list(detect(self.bars))[:2],[("price",65,5,4),("trades",65,5,4)])

    def test_late_signal_excluded(self):
        self.bars[BTC,64,1:4]=101.,99.,100.
        self.bars[BTC,1224,1:4]=102.,99.,102.
        self.assertEqual(list(detect(self.bars)),[])
        self.assertEqual(first(self.bars),{})

    def test_comparison_uses_the_previous_hour_for_range(self):
        btc=self.bars[BTC]
        btc[60:65,2]=70.
        self.assertAlmostEqual(first(self.bars)["trades"][3],101/99-1)
        btc[64,1:4]=101.,99.,100.
        btc[1219,1:4]=102.,99.,102.
        self.assertEqual(first(self.bars)["price"][0],1220)
        self.assertEqual(list(detect(self.bars)),[("price",1220,0,0)])

    def test_stop_with_latency_and_gap(self):
        btc=self.bars[BTC]
        btc[66,2]=97
        btc[68,0]=95
        row=trade(btc,65,10000,1,.0005)
        self.assertEqual(row[:4],[66,67,68,"stop"])
        self.assertEqual(row[6],125)
        self.assertAlmostEqual(row[-1],125*(.95*.999*.9995/(1.001*1.0005)-1))
        self.assertEqual(trade(btc,65,10000,3,.0005)[:4],[68,278,281,"time"])

    def test_capacity_known_at_entry(self):
        btc=self.bars[BTC]
        btc[65,5]=2000
        btc[66,5]=1000
        row=trade(btc,65,10000,1,.0005)
        self.assertEqual(row[6],20)
        self.assertGreater(row[-3],.01)
        btc[65,5]=0
        self.assertIsNone(trade(btc,65,10000,1,.0005))
