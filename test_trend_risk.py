import unittest

try:
    import numpy as np
except ImportError:
    np=None
else:
    from daily_switch import evaluate
    from exits import Order,Exit,MARKETS
    from market import STEP
    from spot_archive import DAY
    from trend_risk import affected,risks,policy


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class RiskTests(unittest.TestCase):
    def test_range_can_precede_high(self):
        data=np.full((4,96),100.)
        data[2,0]=92.
        data[1,-1]=105.
        result=risks(data)
        self.assertAlmostEqual(result["range"],1-92/105)
        self.assertEqual(result["drawdown"],0.)
        self.assertEqual(result["volatility"],0.)
        self.assertAlmostEqual(risks(data[:,::-1])["drawdown"],1-92/105)
        with self.assertRaises(ValueError):
            risks(data[:,:95])
        data[1,10]=99.
        with self.assertRaises(ValueError):
            risks(data)

    def test_skip_at_stop_threshold_leaves_primary(self):
        t=DAY+STEP
        o=Order("BTCUSDT",t,100.,100.,.025)
        main=(t+4*STEP,[Order("SOLUSDT",t+4*STEP,100.,100.,.1)],None)
        plan=[[(t,[o],Exit("extra",hold=1440,target=.006,lead=30,switch_signal=45)),main]]
        for value,expected in ((.079,2),(.08,1)):
            selection=policy(plan,{t:o},{t:{"range":value}},"range")["select_day"](1,0)
            self.assertEqual(len(selection),expected)
            self.assertEqual(selection[-1],main)

    def test_stop_on_first_probe_can_skip_next_without_blocking_primary(self):
        bars={}
        schedule=[]
        for day in (0,1,7,8):
            t=day*DAY+STEP
            o=Order("XRPUSDT",t,100.,2000.,.025)
            group=[(t,[o],Exit("impulse",lead=30))]
            raw=np.tile([100.,100.,100.,100.,500000.,100.,5000.,250000.],(241,1))
            bars[o.pair,t]=raw
            if not day:
                raw[3,2]=89.
            if day==1:
                later=Order(o.pair,t+18*STEP,100.,2000.,.1)
                bars[o.pair,later.time]=raw
                group.append((later.time,[later],None))
            schedule.append(group)
        for own in (False,True):
            parts=[]
            _,log=evaluate(schedule,{},bars,MARKETS[0],0,right=9*DAY,parts=parts,
                           skip_impulse_after_stop=True,independent_impulse=own)
            self.assertEqual([x[1] for x in parts],["impulse","base","impulse"])
            self.assertEqual(log[0][6],"stop")
            self.assertAlmostEqual(log[1][5],(10000+log[0][-1])*(.10 if own else .05))

    def test_associate_each_pair_with_most_recent_prior_stop(self):
        history=[["2022-01-01",1,"XRP","a","b",100.,"stop",0.,-9.,"impulse"],
                 ["2022-01-03",1,"XRP","c","d",100.,"stop",0.,-8.,"impulse"],
                 ["2022-01-10",0,"XRP","e","f",250.,"time",0.,5.,"base"],
                 ["2022-01-11",0,"XRP","g","h",250.,"time",0.,2.,"base"]]
        alternate=[[*r[:5],500.,*r[6:8],10.,"base"] for r in history[2:]]
        self.assertEqual(list(affected(history,alternate)),[
            ["2022-01-03","XRP",-8.,"2022-01-10",7,250.,500.,5.,10.,5.]])
        history.insert(2,["2022-01-10",1,"XRP","y","z",100.,"stop",0.,-7.,"impulse"])
        self.assertEqual([x[0] for x in affected(history,alternate)],["2022-01-03","2022-01-10"])
