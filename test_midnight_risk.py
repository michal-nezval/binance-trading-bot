import unittest

try:
    import numpy as np
except ImportError:
    np=None
else:
    from exits import Exit,Order,trigger
    from market import STEP
    from midnight_risk import variant,contribution
    from midnight_extensions import candidate,minutes
    from midnight_profit import policies,variable
    from daily_policy import SYMBOLS
    from spot_archive import DAY


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class MidnightRiskTests(unittest.TestCase):
    def setUp(self):
        self.data=np.full((6,4,192),100.)
        self.data[4:]=100000.
        self.data[3,1,95]=99.
        self.t=DAY+STEP
        self.order=Order("SOLUSDT",self.t,100.,100.,.025)
        self.policy=Exit("extra",hold=1440,lead=30,target=.006,switch_signal=420)
        self.plan=[[(self.t,[self.order],self.policy),(self.t+29*STEP,[],None)]]

    def test_calendar_boundary_and_lagged_signal(self):
        a=candidate(self.data,96,DAY)
        self.assertEqual((a.pair,a.time),("SOLUSDT",self.t))
        self.data[3,0,96:]=1.
        self.assertEqual(a,candidate(self.data,96,DAY))
        self.data[4,1,96]=10.
        self.assertIsNone(candidate(self.data,96,DAY))
        with self.assertRaises(ValueError):
            candidate(self.data,95,DAY)

    def test_only_completed_previous_day_sets_target(self):
        def threshold():
            return next(policies(self.plan,self.data,SYMBOLS,0,"vol"))[0][2]
        p=threshold()
        self.assertEqual(p.target,.006)
        self.data[:4,:,96:]=1.
        self.assertEqual(p,threshold())
        self.data[3,1,95]=80.
        p=threshold()
        self.assertEqual(p.target,.024)
        self.assertEqual((p.switch_signal,p.hold,p.stop),(420,1440,.08))
        with self.assertRaises(ValueError):
            variable(self.data[:4,1,:95])

    def test_stale_waits_for_completed_minute_and_respects_stop(self):
        b=np.tile([100.,100.,99.,100.],(362,1))
        b[359,3]=99.
        rule=variant(self.plan,"red6")[0][0][2]
        self.assertIsNone(trigger(rule,100.,100.,b,360,359))
        self.assertEqual(trigger(rule,100.,100.,b,360,360),"stale")
        b[359,2]=91.
        self.assertEqual(trigger(rule,100.,100.,b,360,360),"stop")
        changed=variant(self.plan,"stop2")
        self.assertEqual(changed[0][0][2].stop,.02)
        self.assertEqual(changed[0][1],self.plan[0][1])
        self.assertEqual(self.policy.stop,.08)

    def test_midnight_minute_window_includes_terminal_mark(self):
        raw=np.tile([100.,100.,100.,100.,10.,1000.,5.,500.],(1440,1))
        q=np.tile([100.,100.,100.,100.,15000.,7500.],(96,1)).T
        self.assertEqual(minutes(raw,q).shape,(1411,8))
        raw[15,5]=2000.
        with self.assertRaises(ValueError):
            minutes(raw,q)

    def test_lost_rebounds_require_earlier_exit(self):
        rows=[["ETH","00:16",125.,old,new,"time","stop",x,y,y-x]
              for old,new,x,y in (("20:00","12:00",1.,-2.),("17:00","15:00",-8.,-3.),
                                  ("19:00","19:00",1.,-.1))]
        self.assertEqual(contribution(rows)[:5],[3,3,2,1,0])
        self.assertAlmostEqual(contribution(rows)[-2],.9)
