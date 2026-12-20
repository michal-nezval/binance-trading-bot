import unittest
from types import SimpleNamespace

import numpy as np

from weekly_flow import DAY,STEP,signals,choices,qualify


class WeeklyFlowTests(unittest.TestCase):
    def setUp(self):
        self.prior=np.full((6,2,96),100.)
        self.prior[5]=40.
        self.prior[3,0,-1]=95.
        self.prior[4,0,-4:]=150.
        self.prior[5,0,-4:]=85.

    def test_requires_fall_relative_to_btc_and_rising_volume(self):
        self.assertEqual(signals(self.prior),(True,True))
        self.prior[3,1,-1]=94.
        self.assertEqual(signals(self.prior),(False,True))
        self.prior[4,0,-4:]=100.
        self.assertEqual(signals(self.prior),(False,False))

    def test_buyer_share_must_cross_half(self):
        self.prior[5,0,-4:]=75.
        self.assertFalse(signals(self.prior)[1])
        self.prior[5,0,-4:]=80.
        self.prior[5,0,-16:-4]=51.
        self.assertFalse(signals(self.prior)[1])
        self.prior[5,0,-1]=160.
        with self.assertRaises(ValueError):
            signals(self.prior)

    def test_waiting_candle_and_future_are_never_used(self):
        t=DAY+STEP
        data=np.pad(self.prior,((0,0),(0,0),(0,20)),constant_values=np.nan)
        plan=[[(t,[SimpleNamespace(pair="ETHUSDT",time=t)],SimpleNamespace(name="extra"))]]
        self.assertEqual(choices(plan,data,["ETH","BTC"],0),{t:(True,True)})

    def test_cadence_uses_dates_and_never_delays_regular_entry(self):
        t=20*DAY+STEP
        self.assertEqual(qualify("both",{},t,None),"scheduled")
        for days,expected in [(3,""),(4,"early"),(5,"early"),(6,"scheduled")]:
            self.assertEqual(qualify("both",{t:(True,True)},t,t-days*DAY+STEP),expected)
        for rule,expected in [("original",""),("four","early"),("buyers","early"),("drop",""),("both","")]:
            self.assertEqual(qualify(rule,{t:(False,True)},t,t-4*DAY),expected)
