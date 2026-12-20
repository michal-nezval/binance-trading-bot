import unittest

try:
    import numpy as np
except ImportError:
    np=None
else:
    from daily_switch import evaluate
    from exits import Order,Exit,MARKETS
    from market import STEP,stamp
    from spot_archive import DAY
    from weekly_lock import allow,compare,protect
    from weekly_lock_audit import attribution,check


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class LockTests(unittest.TestCase):
    def test_limit_zero_and_threshold(self):
        for rule,expected in (("original",[1,1,1,1]),("lock_trend",[1,1,0,0]),
                              ("room",[1,1,0,1]),("room_only",[0,0,0,1]),
                              ("settled_room",[1,0,0,1]),("negative",[1,0,0,0])):
            self.assertEqual([allow(rule,"impulse",10000,x) for x in (9999,10000,10012.49,10012.5)],expected)
            self.assertTrue(allow(rule,"extra",10000,10001))
        self.assertFalse(allow("lock_all","extra",10000,10001))
        with self.assertRaises(ValueError):
            allow("room","base",10000,10001)

    def test_settled_funds_only_and_monday_reset(self):
        day=stamp("2025-01-03")  # Friday
        bars={}
        plan=[]
        for d in (0,1,3):
            t=day+d*DAY+STEP
            o=Order("BTCUSDT",t,100.,1000.,.01)
            group=[(t,[o],Exit("impulse",lead=30))]
            raw=np.tile([100.,100.,100.,100.,1e6,100.,10000.,500000.],(241,1))
            raw[2:,:]=[105.,105.,105.,105.,1e6,105.,10000.,500000.]
            bars[o.pair,t]=raw
            if d==1:
                # The optional order is declined but the later primary is retained.
                later=Order("ETHUSDT",t+20*STEP,100.,1000.,.01)
                bars[later.pair,later.time]=raw
                group.append((later.time,[later],None))
            plan.append(group)
        seen=[]
        _,log=evaluate(plan,{},bars,MARKETS[0],day,right=day+4*DAY,week_filter=protect("lock_trend",seen))
        self.assertEqual([x[-1] for x in seen],[1,0,1])
        self.assertEqual([x[1] for x in log],[1,0,1])
        self.assertEqual(seen[1][2],10000)
        self.assertAlmostEqual(seen[1][3],10000+log[0][-1])
        self.assertAlmostEqual(seen[2][2],10000+log[0][-1]+log[1][-1])
        self.assertEqual(seen[2][4],0.)

    def test_must_compare_the_same_weeks(self):
        def week(d,value):
            return [d,None,0,1,0.,value,value]
        a=[week(1,-2.),week(2,2.),week(3,1.)]
        b=[week(1,2.),week(2,-2.),week(3,0.)]
        self.assertEqual(compare(a,b),[1,2])
        with self.assertRaises(ValueError):
            compare(a,b[::-1])

    def test_decision_cannot_see_profit_from_later_today(self):
        order=dict(day="2026-03-02",kind="base",paid=100.,sale="2026-03-02 23:25",unsold=0.,pnl=5.)
        gate=dict(slot="2026-03-02 00:15",kind="impulse",opening=10000.,cash=10000.,change=0.,allowed=0)
        ref=dict(rule="room_only",net=.0005,skipped=1)
        self.assertAlmostEqual(check(ref,[order],[gate])[order["day"]],.0005)
        with self.assertRaises(ValueError):
            check(ref,[order],[dict(gate,cash=10005.)])

    def test_shifted_purchases_have_separate_attribution(self):
        base=dict(kind="base",day="2025-01-01",pair="BTCUSDT",paid=100.,pnl=2.)
        original=dict(base,kind="extra",day="2025-01-08",pnl=-8.)
        newer=dict(original,day="2025-01-09",pnl=-5.)
        result=attribution([base,original],[dict(base,pnl=3.),newer])
        self.assertEqual(result[0][-1],1.)
        self.assertEqual(result[1],["extra",1,1,0,8.,-5.,0.,3.])
        with self.assertRaises(ValueError):
            attribution([base,original],[newer])
