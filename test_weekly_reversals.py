import unittest

try:
    import numpy as np
except ImportError:
    np=None
else:
    from daily_switch import evaluate
    from exits import MARKETS,Order,Exit
    from market import STEP
    from spot_archive import ASSETS,DAY
    from weekly_reversals import first_event,merge


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class WeeklyReversalTests(unittest.TestCase):
    def setUp(self):
        self.data=np.full((6,len(ASSETS),192),100.)
        self.data[4]=150000.
        self.data[5]=75000.
        self.j=ASSETS.index("SOL")
        self.t=4*DAY
        self.early=Order("SOLUSDT",self.t+4*STEP,100.,100.,.025)
        self.main=Order("BTCUSDT",self.t+7*STEP,100.,100.,.1)
        self.night=Order("ETHUSDT",self.t+STEP,100.,100.,.025)
        self.plan=[[(self.night.time,[self.night],Exit("extra",hold=1440,lead=30,target=.006)),
                    (self.main.time,[self.main],None)]]

    def test_only_completed_bars_decide_and_shock_does_not_inflate_reserve(self):
        d,j=self.data,self.j
        d[3,j,98]=96.
        d[4,j,98]=600000.
        d[4,j,99]=30000.
        d[5,j,99]=16000.
        event=first_event(d,.75,4.)
        self.assertEqual(event[:3],(4,"SOL",40.))
        self.assertTrue(event[-1])
        self.assertIsNone(first_event(d,1.,4.))
        d[3,j,100:]=20.
        d[4,j,100:]=1e8
        self.assertEqual(event,first_event(d,.75,4.))
        d[5,j,99]=15000.
        self.assertFalse(first_event(d,.75,4.)[-1])
        self.assertEqual(first_event(d,1.,4.)[0],6)

    def test_waiting_period_and_primary_precedence(self):
        _,choose=merge(self.plan,[self.early],3)
        self.assertEqual(choose(4,None),self.plan[0])
        self.assertEqual(choose(4,3*DAY),[self.plan[0][-1]])
        option=choose(4,DAY)
        self.assertEqual(option[0][1],[self.early])
        self.assertEqual(option[0][2].switch_signal,30)
        self.assertEqual(option[-1],self.plan[0][-1])
        with self.assertRaises(ValueError):
            choose(4,4*DAY)

    def test_new_primary_known_before_buy_cancels_earlier_signal(self):
        late=Order("SOLUSDT",self.main.time-STEP,100.,100.,.025)
        _,choose=merge(self.plan,[late],1)
        self.assertEqual(choose(4,DAY),[self.plan[0][-1]])

    def test_different_day_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate(self.plan,{},{},MARKETS[0],self.t,right=self.t+DAY,
                     select_day=lambda day,last:[(self.t+DAY,[self.main],None)])

    def test_only_impulse_clock_is_optional(self):
        baseline=[]
        bars={}
        for day in (0,6):
            t=day*DAY+STEP
            o=Order("ETHUSDT",t,100.,1000.,.025)
            bars[o.pair,t]=np.tile([100.,100.,100.,100.,100000.,100.,1000.,50000.],(241,1))
            baseline.append([(t,[o],Exit("extra",lead=30))])
        bars[self.early.pair,self.early.time]=bars["ETHUSDT",STEP]
        groups,choose=merge(baseline,[self.early],1)
        for reset,expected in ((True,["extra","impulse"]),(False,["extra","impulse","extra"])):
            parts=[]
            evaluate(groups,{},bars,MARKETS[0],0,right=7*DAY,select_day=choose,parts=parts,
                     reset_on_impulse=reset)
            self.assertEqual([r[1] for r in parts],expected)
