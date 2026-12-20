import unittest
from dataclasses import replace

try:
    import numpy as np
except ImportError:
    np=None
else:
    from adaptive_target import FIXED,change,forecast,matched,signals,threshold
    from engine import Costs
    from exits import Exit,MARKETS,Order
    from market import STEP
    from target_audit import analyze,check,shuffle


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class TargetTests(unittest.TestCase):
    def setUp(self):
        self.t=98*STEP
        self.order=Order("ETHUSDT",self.t,100.,1000.,.025)
        self.policy=Exit("extra",lead=30,target=.006,switch_signal=30)
        self.plan=[[(self.t,[self.order],self.policy),(self.t+3*STEP,[],None)]]

    def test_only_96_returns_closed_at_signal(self):
        data=np.full((4,1,145),np.nan)
        data[3,0,:97]=np.exp(np.arange(97)*.005)
        expected=.005*np.sqrt(14)
        self.assertAlmostEqual(signals(self.plan,data,["ETH"],0)[self.t],expected)
        self.assertEqual(threshold(expected),.009)
        self.assertEqual(threshold(0.),.0045)
        self.assertEqual(threshold(.25),.018)
        with self.assertRaises(ValueError):
            forecast(data[3,0],96)
        with self.assertRaises(ValueError):
            forecast(data[3,0],98)
        with self.assertRaises(ValueError):
            threshold(float("nan"))

    def test_only_target_changes_and_primary_takes_priority(self):
        revised=change(self.plan,{self.t:.009})
        self.assertEqual(revised[0][0][2],replace(self.policy,target=.009))
        self.assertEqual(revised[0][1],self.plan[0][1])
        bars=np.tile([100.,100.,100.,100.,1e6,100.,1e4,5e5],(241,1))
        bars[2:,1]=100.5
        bars[2:,3]=100.5
        rows=list(matched(self.plan,{("ETHUSDT",self.t):bars},{self.t:0.},MARKETS[0]))
        self.assertEqual(len(rows),len(FIXED))
        self.assertEqual([r[5] for r in rows],[1,0,0,0,0])
        self.assertEqual([r[7] for r in rows],["target"]+["switch"]*4)
        self.assertEqual(rows[0][8],7)
        fields="market day pair volatility bp adaptive paid reason last_minute gross net".split()
        records=[dict(zip(fields,map(str,r))) for r in rows]
        ref={records[1]["day"]:records[1]}
        audited=list(check(records,ref,Costs()))
        scenario=list(analyze(MARKETS[0],audited,"full"))[0]
        self.assertAlmostEqual(scenario[5]-scenario[6]-scenario[7],scenario[8])
        self.assertAlmostEqual(scenario[5],0.)
        self.assertLess(scenario[8],0.)
        records[0]["adaptive"]="0"
        with self.assertRaises(ValueError):
            list(check(records,ref,Costs()))

    def test_shuffle_preserves_each_month(self):
        matrix=np.array([[1.,2.],[1.,2.],[10.,20.],[10.,20.]])
        dates=["2026-01-01","2026-01-02","2026-02-01","2026-02-02"]
        np.testing.assert_array_equal(shuffle(matrix,np.array([1,0,1,1]),dates,100),np.full(100,43.))
