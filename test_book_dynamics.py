import json
import unittest
import tempfile
from pathlib import Path

import book_dynamics as bd
import test_daily_policy as daily
from daily_policy import closed_days
from market import STEP, HOUR
from spot_archive import DAY
from weekly_policy import DYNAMIC, last_purchase

M = bd.MINUTE


class DynamicPaperTests(unittest.TestCase):
    step = daily.DailyPaperTests.step

    def setUp(self):
        daily.DailyPaperTests.setUp(self)
        self.day = daily.DailyPaperTests.midnight_setup(self)
        self.entry = self.day+STEP
        self.tick(self.day-2*STEP)

    def tick(self, t, **kwargs):
        return self.step(t, account=DYNAMIC, **kwargs)

    def buy(self, depths=(200,230,260), bids=(99.97,99.98,99.98)):
        self.assertEqual(self.tick(self.day)["targets"], ["SOL"])
        for i,(depth,bid) in enumerate(zip(depths,bids)):
            if depth:
                self.tick(self.entry-(3-i)*M, depth=depth, bid=bid)
        # A smaller book at the actual entry cannot change the prior three observations.
        return self.tick(self.entry, depth=180)

    def checks(self):
        return self.db.execute("SELECT result FROM dynamic_checks ORDER BY t").fetchall()

    def test_loss_after_fees_triggers_only_on_next_book(self):
        pos = self.buy()["positions"]["SOL"]
        self.assertAlmostEqual(pos["cost"],125.)
        self.assertEqual(self.checks(),[("pass",)])
        self.tick(self.entry+HOUR-1000,bid=99.)
        self.assertEqual(self.checks(),[("pass",)])
        t=self.entry+HOUR
        st=self.tick(t,bid=100.10)
        self.assertEqual(st["positions"]["SOL"]["review_steps"],5)
        self.assertEqual(self.checks()[-1],("exit",))
        self.assertEqual(self.db.execute("SELECT count(*) FROM fills WHERE account=22").fetchone()[0],1)
        for i in range(1,6):
            st=self.tick(t+i*M,bid=99.)
        self.assertFalse(st["positions"])
        rows=self.db.execute("SELECT t,reason,qty FROM fills WHERE side='SELL' AND account=22").fetchall()
        self.assertEqual(len(rows),5)
        self.assertEqual(rows[0][0],t+M+1000)
        self.assertTrue(all(r[1]==bd.EARLY_EXIT for r in rows))
        self.assertAlmostEqual(sum(r[2] for r in rows),pos["qty"])
        self.assertAlmostEqual(closed_days(self.db,22)[0][2],st["cash"]-10000)

    def test_flat_depth_rejected_and_comparison_still_buys(self):
        self.step(self.day,account=20)
        control=self.step(self.entry,account=20)
        rejected=self.buy(depths=(200,230,230))
        self.assertFalse(rejected["positions"])
        self.assertIn("SOL",control["positions"])
        self.assertEqual(self.checks(),[("weak",)])
        self.assertIsNone(last_purchase(self.db,22))
        self.assertEqual(last_purchase(self.db,20),self.day//DAY)
        self.assertEqual(self.db.execute("SELECT side FROM fills WHERE account=22").fetchall(),[("SKIP",)])
        self.assertEqual(self.db.execute("SELECT status FROM paper_decision WHERE account=22 AND due IS NOT NULL").fetchone(),("skipped",))
        self.db.execute("UPDATE quotes SET t=t+?",(DAY,))
        self.assertEqual(self.tick(self.day+DAY)["due"],self.entry+DAY)

    def test_falling_best_bid_rejected(self):
        self.assertFalse(self.buy(bids=(99.99,99.98,99.99))["positions"])
        self.assertEqual(self.checks(),[("weak",)])

    def test_missing_minute_never_filled_from_future(self):
        self.assertFalse(self.buy(depths=(200,None,260))["positions"])
        self.assertEqual(self.checks(),[("missing",)])
        self.assertFalse(self.tick(self.entry+M,depth=300)["positions"])
        self.assertEqual(len(self.checks()),1)

    def test_positive_review_runs_once(self):
        self.buy()
        self.tick(self.entry+HOUR,bid=100.50)
        st=self.tick(self.entry+HOUR+M,bid=98.)
        self.assertNotIn("review_steps",st["positions"]["SOL"])
        self.assertEqual(self.checks(),[("pass",),("hold",)])

    def test_thin_book_retries_and_late_does_not_invent_sale(self):
        self.buy()
        self.tick(self.entry+HOUR,depth=.01)
        st=self.tick(self.entry+HOUR+3*M,bid=98.)
        self.assertEqual(self.checks(),[("pass",),("thin",),("late",)])
        self.assertNotIn("review_steps",st["positions"]["SOL"])

    def test_stop_overrides_scheduled_sale(self):
        self.buy()
        self.tick(self.entry+HOUR)
        st=self.tick(self.entry+HOUR+M,bid=90.)
        self.assertFalse(st["positions"])
        self.assertEqual(self.db.execute("SELECT reason FROM fills WHERE account=22 AND side='SELL'").fetchall(),[("Stop-loss",)])

    def test_primary_bypasses_filter_and_review(self):
        self.tick(self.day,drop=True)
        self.assertIn("BTC",self.tick(self.entry)["positions"])
        self.assertNotIn("review_steps",self.tick(self.entry+HOUR)["positions"]["BTC"])

    def test_primary_supersedes_rejected_midnight_signal(self):
        self.buy(depths=(200,None,300))
        self.tick(self.entry+STEP,drop=True)
        self.assertIn("BTC",self.tick(self.entry+2*STEP)["positions"])

    def test_audit_and_reference_use_common_start(self):
        self.buy()
        state=self.tick(self.entry+HOUR)
        self.db.execute("CREATE TABLE paper_equity(account,t,equity)")
        self.db.execute("INSERT INTO paper_equity VALUES(20,?,9900)",(state["start"],))
        with tempfile.TemporaryDirectory() as tmp:
            data=bd.report(self.db,Path(tmp),{22:state,20:dict(risk=dict(mark=9999))})
            self.assertAlmostEqual(data["reference"],.01)
            self.assertLess(data["recent"][0][3],0)
            self.assertIn("pass",(Path(tmp)/"weekly-dynamic-checks.csv").read_text(encoding="utf-8"))
        raw=self.db.execute("SELECT samples FROM dynamic_checks WHERE phase='entry'").fetchone()[0]
        self.assertTrue(all(s[0]<self.entry for s in json.loads(raw)))
