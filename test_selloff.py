import unittest

from selloff_turn import decisions,CUTOFF

try:
    import numpy as np
except ImportError:
    np=None


class TurnTests(unittest.TestCase):
    def setUp(self):
        self.btc=[(100,50,10)]*1200
        self.coin=self.btc.copy()

    def test_requires_both_markets_on_same_completed_minute(self):
        self.btc[65]=(101,100,75)
        self.coin[66]=(101,100,75)
        self.assertEqual(decisions(self.btc,self.coin,65),{"direct":65,"wait":80})
        self.btc[67]=(102,100,50)
        self.coin[67]=(102,100,95)
        self.assertEqual(decisions(self.btc,self.coin,65)["green"],68)
        self.assertNotIn("buyers",decisions(self.btc,self.coin,65))
        self.btc[68]=self.coin[68]=(103,100,80)
        result=decisions(self.btc,self.coin,65)
        self.assertEqual(result["buyers"],69)
        self.coin[69]=(float("nan"),0,0)
        self.assertEqual(decisions(self.btc,self.coin,65),result)

    def test_late_signals_never_push_past_cutoff(self):
        self.btc[CUTOFF-1]=self.coin[CUTOFF-1]=(101,50,40)
        self.assertEqual(decisions(self.btc,self.coin,CUTOFF-2),
                         {"direct":CUTOFF-2,"green":CUTOFF,"buyers":CUTOFF})
        self.assertEqual(decisions(self.btc,self.coin,CUTOFF),{"direct":CUTOFF})
        with self.assertRaises(ValueError):
            decisions(self.btc,self.coin,CUTOFF+1)

    def test_bad_volume_or_incomplete_series_does_not_confirm(self):
        with self.assertRaises(ValueError):
            decisions(self.btc[:75],self.coin,65)
        self.btc[66]=(100,1,2)
        with self.assertRaises(ValueError):
            decisions(self.btc,self.coin,65)


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class MinuteTests(unittest.TestCase):
    def test_drawdown_orders_high_before_low_and_skips_missing_days(self):
        from prior_drop import drawdown
        hi,lo=np.full(96,100.),np.full(96,100.)
        lo[0]=90.
        self.assertAlmostEqual(drawdown(hi,lo),0)
        hi[0]=110.
        self.assertAlmostEqual(drawdown(hi,lo),1-100/110)
        lo[8]=np.nan
        self.assertIsNone(drawdown(hi,lo))

    def test_warning_does_not_read_current_day(self):
        from prior_drop import warnings
        from exits import Order
        from spot_archive import DAY
        data=np.full((6,1,192),100.)
        data[2,0,96:]=1.
        o=Order("ETHUSDT",DAY,100.,10000.,.1)
        plan=[[(DAY,[o],None)]]
        self.assertEqual(warnings(plan,data,["ETH"],0),{(1,"ETHUSDT"):0.})
        data[2,0,95]=89.
        self.assertAlmostEqual(warnings(plan,data,["ETH"],0)[1,o.pair],.11)

    def test_position_limits_and_warning_without_stacking(self):
        from daily_switch import evaluate
        from exits import MARKETS,Order
        from prior_size import sizing
        from spot_archive import DAY
        o=Order("ETHUSDT",DAY,100.,10000.,.2)
        rule=sizing("selective",{(1,o.pair)})
        self.assertAlmostEqual(rule(o,False,1),.3)
        self.assertAlmostEqual(rule(o,False,3),.2)
        self.assertAlmostEqual(rule(o,True,1),.1)
        bars={(o.pair,DAY):np.tile([100.,100.,100.,100.,1e7,100.,1e5,5e6],(241,1))}
        plan=[[(DAY,[o],None)]]
        _,ledger=evaluate(plan,{},bars,MARKETS[0],DAY,right=2*DAY,size_rule=rule,trim_days={(1,o.pair)})
        self.assertAlmostEqual(ledger[0][5],1000.)
        with self.assertRaises(ValueError):
            evaluate(plan,{},bars,MARKETS[0],DAY,right=2*DAY,size_rule=lambda *args:.4)

    def test_minute_rebuild_and_signal_before_the_wait(self):
        from selloff_minutes import rebuild
        from selloff_2021 import evening_from_panel
        from market import STEP
        raw=np.tile([100.,100.,100.,100.,50.,5000.,100.,3000.],(4,1440,1))
        raw[1,1169,3]=95
        raw[2,1170:1185,3]=50
        raw[0,:15,5]=100
        grid=rebuild(raw,np.full((4,96),1e5))
        self.assertEqual(grid[4,0,96],1500)
        self.assertEqual(grid[4,0,95],1e5)
        bars={}
        order=evening_from_panel(grid,0,raw,bars)
        self.assertEqual(order.pair,"SOLUSDT")
        self.assertEqual(order.time,79*STEP)
        self.assertEqual(len(bars[order.pair,order.time]),241)

    def test_replay_clips_at_both_calendar_boundaries(self):
        from daily_switch import evaluate
        from exits import MARKETS
        from spot_archive import DAY
        with self.assertRaises(ValueError):
            evaluate([],{}, {},MARKETS[0],DAY,right=DAY)
        result,ledger=evaluate([[(0,None,None)],[(2*DAY,None,None)]],{}, {},MARKETS[0],DAY,right=2*DAY)
        self.assertEqual(result[:6],[0]*6)
        self.assertFalse(ledger)

    def test_isolation_only_separates_the_selloff(self):
        from daily_switch import evaluate
        from exits import MARKETS,Order,Exit
        from spot_archive import DAY
        bars={}
        groups=[]
        for i,kind in enumerate(("impulse",None,"extra","impulse")):
            t=i*DAY
            order=Order("SOLUSDT",t,100.,10000.,.025)
            arr=np.tile([100.,100.,100.,100.,1e7,100.,1e5,5e6],(241,1))
            if not i:
                arr[2,2]=90.
            bars["SOLUSDT",t]=arr
            groups.append([(t,[order],Exit(kind) if kind else None)])
        for isolated in (False,True):
            _,trades=evaluate(groups,{},bars,MARKETS[0],0,right=4*DAY,independent_impulse=isolated)
            self.assertEqual(trades[0][6],"stop")
            cash=10000.
            for i,r in enumerate(trades):
                reduced=i==3 or (i>0 and not isolated)
                self.assertAlmostEqual(r[5]/cash,.0125 if reduced else .025)
                cash+=r[-1]
