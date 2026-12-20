import tempfile
import unittest
from pathlib import Path

from daily_calendar import weekly_report
from market import utc
from spot_archive import DAY
from weekly_policy import allowed,due,weekday

try:
    import numpy as np
except ImportError:
    np=None
else:
    from daily_switch import evaluate
    from exits import Order,Exit,MARKETS
    from market import STEP
    from weekly_windows import gaps,summary
    from weekly_session import attribution,horizon
    from weekly_session_audit import distribution


class WeeklyTests(unittest.TestCase):
    @unittest.skipIf(np is None,"Offline replay requires NumPy")
    def test_weekly_source_accounts_for_empty_skipped_and_mixed_weeks(self):
        def row(day,extra,paid,pnl):
            return [utc(day*DAY)[:10],extra,"BTCUSDT","","",paid,"",0.,pnl]
        ledger=[row(3,0,20.,10.),row(4,1,0.,0.),row(11,0,250.,1.),row(12,1,125.,-2.),
                row(18,1,125.,1.),row(25,1,125.,-1.)]
        weeks=list(attribution(ledger,3*DAY,26*DAY))
        self.assertEqual([r[1] for r in weeks],["idle","mixed","extra"])
        self.assertEqual(weeks[1][2:7],[1,1,1.,-2.,-1.])
        self.assertAlmostEqual(weeks[1][-1],-1/10010.)

    @unittest.skipIf(np is None,"Offline replay requires NumPy")
    def test_session_extends_only_fallback_and_preserves_signal_switch(self):
        plan=[[(STEP,[],Exit("extra",lead=30,target=.006,switch_signal=45)),(5*STEP,[],None)]]
        changed=horizon(plan,True)
        p=changed[0][0][2]
        self.assertEqual((p.hold,p.switch_signal,p.target),(1440,45,.006))
        self.assertEqual(changed[0][1],plan[0][1])
        self.assertEqual(plan[0][0][2].hold,210)

    @unittest.skipIf(np is None,"Offline replay requires NumPy")
    def test_trades_use_paid_not_account_size(self):
        results=distribution({i:dict(paid=cost,pnl=gain) for i,(cost,gain) in
                              enumerate(((100,1),(200,2),(50,-2)))})
        self.assertEqual(results[:2],[2,1])
        self.assertAlmostEqual(results[2],.01)
        self.assertAlmostEqual(results[4],-.04)
        self.assertAlmostEqual(results[5],.5)

    def test_decision_by_actual_slot(self):
        evening=19*3600000+45*60000
        due_now=allowed("clock")
        self.assertTrue(due_now(evening,"extra",None))
        self.assertFalse(due_now(5*DAY+evening,"extra",0))
        self.assertTrue(due_now(6*DAY+evening,"extra",evening-1))
        self.assertFalse(due_now(6*DAY+evening,"extra",evening))
        self.assertTrue(due_now(7*DAY+evening,"extra",evening))
        self.assertTrue(allowed("reserve")(6*DAY+evening,"extra",evening))
        self.assertFalse(allowed("rolling")(6*DAY+evening,"extra",0))

    def test_day_seven_and_calendar_boundaries(self):
        self.assertEqual(weekday(4),0)
        self.assertTrue(due(4,None,"rolling"))
        self.assertFalse(due(10,4,"rolling"))
        self.assertTrue(due(11,4,"rolling"))
        self.assertTrue(due(10,3,"sunday"))
        self.assertFalse(due(10,4,"sunday"))
        self.assertTrue(allowed("first")(11*DAY,"impulse",10*DAY))
        self.assertFalse(allowed("first")(12*DAY,"impulse",11*DAY))
        self.assertFalse(allowed("first_only")(10*DAY,"extra",None))
        with self.assertRaises(ValueError):
            due(1,2,"rolling")

    def test_week_classification_excludes_incomplete_data(self):
        days=[[utc(d*DAY)[:10],18,"no_signal",None,1440,96,96,1.,0,0,0,""] for d in range(4,11)]
        with tempfile.TemporaryDirectory() as directory:
            def result(now=11*DAY):
                return weekly_report(Path(directory),days,now)[0][3:]
            self.assertEqual(result(),[0,0,"idle"])
            days[0][2:4]=["win",3.]
            days[-1][2:4]=["loss",-2.]
            self.assertEqual(result(),[2,1.,"win"])
            self.assertEqual(result(11*DAY-1),[2,None,"partial"])
            days[2][9]=1
            self.assertEqual(result(),[2,None,"partial"])
            days.pop(2)
            self.assertEqual(result(),[2,None,"partial"])


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class SpacingTests(unittest.TestCase):
    def test_failed_buy_is_not_a_new_reference_time(self):
        plan,bars=[],{}
        for day in (0,5,6,7,13,14):
            slot=day*DAY+(79 if day else 1)*STEP
            order=Order("BTCUSDT",slot,100.,0. if day==6 else 2000.,.0125)
            plan.append([(slot,[order],Exit("extra",lead=30,target=.006) if day else None)])
            bars[order.pair,slot]=np.tile([100.,100.,100.,100.,1e6,100.,1e4,5e5],(241,1))
        result,log=evaluate(plan,{},bars,MARKETS[0],0,right=15*DAY,allow_extra=allowed("clock"))
        self.assertEqual(result[0],3)
        self.assertEqual([r[6] for r in log],["time","skip","time","time"])
        self.assertEqual([r[-1] for r in gaps(log)],[187.5,168.])
        self.assertEqual(list(gaps(log+[log[-1]])),list(gaps(log)))

    def test_window_summary_counts_strictly_profitable_accounts(self):
        sample=dict(start="2023-01-01",net=.3,dd=.2,extra_net=0.,ex3=.1,daily=.31,
                    weeks=52,active_weeks=52,gaps_168=1,max_hours=173.,win_weeks=26,loss_weeks=26)
        self.assertEqual(summary([sample])[6:],[1,1,0,0,1,0,173.,0])
        with self.assertRaises(ValueError):
            summary([sample,sample])
