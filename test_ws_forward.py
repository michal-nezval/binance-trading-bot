import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_ws_paper import quote
from ws_paper import Forward,DAY,STEP,evaluate,publish,qualifies,valuation
from ws_holdout import signals
from ws_replay import ledger


class ForwardTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.pair=Forward(self.db)
        self.t=DAY+STEP

    def emit(self,i,p,share=.65):
        t=self.t+i*1000
        self.pair.apply(dict(quote(t,p,demand=share),type="book"),t+10)

    def warm(self,share=.65):
        for i in range(-900,1):
            self.emit(i,101 if i<-120 else 100 if i<0 else 100.25,share)

    def test_control_only_keeps_real_book_and_replayable_signal(self):
        self.warm(.48)
        self.assertIsNone(self.pair.main.state["pending"])
        self.assertEqual(self.pair.control.state["pending"]["t"],self.t)
        data=json.loads(self.db.execute("SELECT detail FROM control_journal WHERE action='SIGNAL'").fetchone()[0])
        m=evaluate(data["history"])
        self.assertEqual(m,data["metrics"])
        self.assertEqual(m["sustained"],0)
        self.assertFalse(qualifies(m))
        self.assertTrue(qualifies(m,False))
        self.assertEqual(self.pair.control.history,self.pair.main.history)
        self.assertEqual(list(signals(self.pair.main)),[])
        self.assertEqual(list(signals(self.pair.control))[0][-2:], [0.,60])
        self.emit(1,100.25)
        self.assertEqual(self.pair.control.state["buys"],1)
        self.assertIsNone(valuation(self.pair.control,self.t+7000))
        self.assertEqual(self.pair.main.state["cash"],10000)
        self.pair=Forward(self.db)
        self.emit(2,98.)
        self.emit(3,98.)
        self.assertLess(self.pair.control.state["cash"],10000)
        self.assertEqual(self.pair.control.state["exits"],1)
        self.assertEqual(self.pair.main.state["exits"],0)
        self.assertFalse(ledger(self.pair.main))
        self.assertLess(ledger(self.pair.control)[0][-1],0)
        with tempfile.TemporaryDirectory() as folder:
            dest=Path(folder)
            publish(self.pair.main,self.t+3100,dest,self.pair.control)
            self.assertNotIn("SELL",(dest/"trades.csv").read_text(encoding="utf-8"))
            self.assertIn("SELL",(dest/"control.csv").read_text(encoding="utf-8"))

    def test_matching_entry_and_exit_at_high_pressure(self):
        self.warm()
        for i,p in enumerate((100.26,103,103),1):
            self.emit(i,p)
        self.assertEqual(self.pair.control.state,self.pair.main.state)
        self.assertEqual(self.pair.control.state["wins"],1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM samples").fetchone()[0],181)

    def test_signal_verifier_detects_changed_observation(self):
        self.warm()
        data=json.loads(self.db.execute("SELECT detail FROM journal").fetchone()[0])
        data["history"][-1][1]=95
        self.db.execute("UPDATE journal SET detail=?",(json.dumps(data),))
        with self.assertRaises(ValueError):
            list(signals(self.pair.main))

    def test_gap_cancels_both_and_clears_history(self):
        self.warm()
        self.pair.apply(dict(type="gap",reason="test",asset="SOL"),self.t+300)
        self.emit(1,100.25)
        for trial in (self.pair.main,self.pair.control):
            self.assertIsNone(trial.state["pending"])
            self.assertIsNone(trial.state["pos"])
            self.assertEqual(len(trial.history["SOL"]),1)

    def test_verified_refresh_preserves_history_but_gap_resets_it(self):
        self.warm(.48)
        t=self.t+1000
        self.pair.apply(dict(quote(t,100.25),type="book",refreshes=1,refreshFailures=0),t+10)
        self.assertEqual(self.pair.main.refreshes["SOL"],(1,0))
        self.assertIsNotNone(self.pair.main.metrics["SOL"])
        self.assertEqual(self.pair.main.history,self.pair.control.history)
        self.assertEqual(self.pair.main.gaps,0)
        self.pair.apply(dict(type="gap",reason="test",asset="SOL"),t+300)
        self.assertEqual(self.pair.main.refreshes["SOL"],(1,0))
        self.assertFalse(self.pair.main.metrics)

    def test_one_side_failure_cannot_commit_other_buy(self):
        self.warm()
        with patch.object(self.pair.control,"buy",side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.emit(1,100.26)
        self.pair=Forward(self.db)
        for trial in (self.pair.main,self.pair.control):
            self.assertEqual(trial.state["cash"],10000)
            self.assertIsNone(trial.state["pending"])
            self.assertEqual(self.db.execute(f"SELECT count(*) FROM {trial.journal} WHERE action='BUY'").fetchone()[0],0)
