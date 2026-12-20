import unittest

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from morning_range import LAST_CLOSE,RANGE,signals
    from morning_audit import audit
    from exits import MARKETS


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class RangeTests(unittest.TestCase):
    def setUp(self):
        self.bars=np.full((6,4,LAST_CLOSE),100.)
        self.bars[1]=101.
        self.bars[2]=99.
        self.bars[5]=50.
        self.vol=np.full((4,LAST_CLOSE),50.)

    def picks(self):
        return {name:(i,j,p) for name,i,j,p in signals(self.bars,self.vol)}

    def test_completed_bar_and_first_crossing_only(self):
        self.bars[1,2,RANGE]=105.
        self.assertFalse(self.picks())
        self.bars[3,2,RANGE]=102.
        self.assertEqual(self.picks(),{"break":(33,2,101.)})
        self.bars[:,:,RANGE+1:]=np.nan
        self.assertEqual(self.picks(),{"break":(33,2,101.)})

    def test_confirmed_crossing_uses_own_earliest_time(self):
        self.bars[3,0,RANGE]=102.
        self.bars[3,1,RANGE+1]=103.
        self.bars[3,2,RANGE+1]=102.
        self.bars[5,:,RANGE+1]=60.
        self.assertEqual(self.picks(),{"break":(33,0,101.),"break_flow":(34,1,101.)})
        self.vol[1,RANGE+1]=np.nan
        self.assertEqual(self.picks()["break_flow"],(34,2,101.))
        self.vol[2,RANGE+1]=51.
        self.assertNotIn("break_flow",self.picks())

    def test_reclaim_requires_close_below_and_return_inside_window(self):
        self.bars[3,1,-2]=99.
        self.assertFalse(self.picks())
        self.bars[3,1,-2]=98.
        self.bars[5,1,-1]=55.
        self.assertEqual(self.picks(),{"reclaim":(78,1,99.)})
        self.bars[5,1,-1]=56.
        self.assertEqual(self.picks()["reclaim_flow"],(78,1,99.))
        self.bars[0,0,RANGE]=np.nan
        self.assertFalse(self.picks())

    def test_same_size_crossing_respects_declared_order(self):
        self.bars[3,:,RANGE]=102.
        self.assertEqual(self.picks()["break"],(33,0,101.))
        with self.assertRaises(ValueError):
            list(signals(self.bars[:,:,:-1],self.vol))

    def test_confirmed_ledger_matches_date_and_costs(self):
        day="2023-02-01"
        trade=dict(day=day,paid=200,pnl=2,kind="morning",pair="ETHUSDT",
                   entry_utc=day+" 08:31",last_sale_utc=day+" 10:00",residual=0)
        summary=dict(active=1,wins=1,net=.0002,morning_days=1,morning_wins=1)
        decisions={day:dict(asset="ETH",decision_utc=day+" 08:15")}
        count,turnover,gross,costs,net,limit=audit([trade],summary,decisions,MARKETS[0])
        self.assertEqual(count,1)
        self.assertAlmostEqual(gross-costs,2)
        self.assertLess(turnover,200)
        self.assertGreater(limit,0)
        for change in (dict(entry_utc=day+" 08:30"),dict(pnl=1),dict(residual=1),dict(pair="SOLUSDT")):
            with self.assertRaises(ValueError):
                audit([dict(trade,**change)],summary,decisions,MARKETS[0])
