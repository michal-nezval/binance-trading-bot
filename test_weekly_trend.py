import unittest

try:
    import numpy as np
except ImportError:
    np=None
else:
    from exits import Order,Exit
    from market import STEP
    from spot_archive import DAY,ASSETS
    from weekly_trend import regime,candidates,selector
    from weekly_trend_audit import audit


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class WeeklyTrendTests(unittest.TestCase):
    def setUp(self):
        self.t=31*DAY+STEP
        self.base=Order("XRPUSDT",self.t,100.,100.,.025)
        self.main=(self.t+4*STEP,[Order("ETHUSDT",self.t+4*STEP,100.,100.,.1)],None)
        self.plan=[[(self.t,[self.base],Exit("extra",hold=1440,lead=30,target=.006,switch_signal=45)),self.main]]
        self.growth=Order("BTCUSDT",self.t,100.,100.,.025)

    @staticmethod
    def closes(recent,last):
        return np.r_[np.linspace(100,recent,24),np.linspace(recent,last,8)[1:]]

    def test_exclude_full_signal_and_flat(self):
        self.assertIsNone(regime(self.closes(110,120)))
        self.assertIsNone(regime(self.closes(100,100)))
        for values,key in [((100,108),"fast"),((90,98),"relief"),((112,115),"slow"),((120,115),"dip")]:
            self.assertEqual(regime(self.closes(*values))[0],key)

    def test_only_closed_days_rank_the_candidate(self):
        data=np.full((6,len(ASSETS),32*96),100.)
        data[4]=150000.
        data[3,0,95:31*96:96]=self.closes(100,108)
        data[3,ASSETS.index("SOL"),31*96-1]=115.
        known={(a+"USDT",self.t):None for a in ASSETS}
        def find():
            return list(candidates(self.plan,data,ASSETS,0,known))
        observed=find()
        self.assertEqual([o.pair for t,state,pick,o,move in observed],["SOLUSDT","BTCUSDT"])
        data[3,:,31*96:]=1.
        data[3,ASSETS.index("ETH"),31*96:]=999.
        self.assertEqual(find(),observed)
        data[4,ASSETS.index("SOL"),31*96]=30.
        self.assertEqual([r[2] for r in find()],["btc"])

    def test_cadence_and_switch_preserved(self):
        for policy in ("between","replace","both"):
            choose=selector(self.plan,{self.t:self.growth},policy)
            for previous,due in ((None,True),(25*DAY,True),(26*DAY,False)):
                batch=choose(31,previous)
                self.assertEqual(batch[-1],self.main)
                if policy=="replace" and not due:
                    self.assertEqual(batch,[self.main])
                elif policy=="between" and due:
                    self.assertEqual(batch,self.plan[0])
                else:
                    self.assertEqual(batch[0][1],[self.growth])
                    self.assertEqual(batch[0][2].target,0.)
                    self.assertEqual(batch[0][2].switch_signal,45)
            with self.assertRaises(ValueError):
                choose(31,31*DAY)

    def test_audit_probe_cannot_postpone_scheduled_buy(self):
        ref=dict(period="full",market="normal",group="fast",pick="leader",policy="between",
                 net=.0003,primary_pnl=0,midnight_pnl=2,trend_pnl=1)
        def purchase(day,kind):
            d=f"2023-02-{day:02d}"
            return dict(ref,day=d,kind=kind,pair="BTCUSDT",extra="1",paid=125,pnl=1,unsold=0,
                        entry=d+" 00:16",sale=d+" 23:19",reason="time")
        flags={(False,"2023-02-04","fast","leader"):"BTCUSDT"}
        ledger=[purchase(1,"extra"),purchase(4,"impulse"),purchase(7,"extra")]
        self.assertEqual(len(audit(ref,ledger,flags)[0]),3)
        for change in (dict(pair="SOLUSDT"),dict(paid=130),dict(reason="target"),dict(entry="2023-02-04 00:15")):
            with self.assertRaises(ValueError):
                audit(ref,[ledger[0],dict(ledger[1],**change),ledger[2]],flags)
        with self.assertRaises(ValueError):
            audit(ref,ledger[:2]+[purchase(6,"extra")],flags)
