import unittest
from datetime import date,timedelta

from market import STEP,stamp
from midnight_counterfactual import permission
from midnight_counterfactual_audit import replay,paired
from midnight_defer import allow
from spot_archive import DAY


class WeeklyCounterfactual(unittest.TestCase):
    def test_sunday_with_no_previous_buy_this_week(self):
        t=stamp("2026-12-20")+STEP
        sunday=permission("sunday")
        self.assertTrue(sunday(t,"extra",None))
        self.assertTrue(sunday(t,"extra",t-7*DAY+STEP))
        self.assertFalse(sunday(t,"extra",t-6*DAY))
        self.assertFalse(sunday(t-DAY,"extra",None))
        self.assertTrue(permission("account20")(t,"extra",t-6*DAY))
        self.assertFalse(permission("seven")(t,"extra",t-6*DAY))

    def test_defer_only_on_sixth_day_and_recheck_last_buy(self):
        t=stamp("2026-12-20")+STEP
        last=t-6*DAY
        for change,ok in ((-.001,False),(0.,True),(.01,True)):
            gate=allow({t:([-.02,change],set())})
            self.assertEqual(gate(t,"extra",last),ok)
            self.assertTrue(gate(t+DAY,"extra",last))
            self.assertFalse(gate(t+DAY,"extra",t+STEP))
            self.assertTrue(gate(t,"extra",None))
            with self.assertRaises(ValueError):
                gate(t,"extra",t+DAY)

    def test_audit_includes_idle_weeks_and_prior_cash(self):
        start=date(2026,12,6)
        end=start+timedelta(days=15)
        def purchase(d,pnl,extra="0"):
            return dict(day=d,paid=100.,pnl=pnl,extra=extra,entry=d+" 00:16",
                        sale=d+" 00:36",unsold=0.)
        trades=[purchase("2026-12-06",10.),purchase("2026-12-14",-1.,"1")]
        cash,weeks=replay(trades,"account20",start,end)
        self.assertEqual(cash,10009.)
        self.assertEqual(weeks["2026-12-07"],(0,0,0.))
        self.assertAlmostEqual(weeks["2026-12-14"][2],-1./10010)
        with self.assertRaises(ValueError):
            replay(trades,"primary",start,end)

    def test_paired_identical_paths(self):
        series=[.01,-.02,0.]*10
        self.assertEqual(list(paired(series,series)),[0.,0.,0.])
