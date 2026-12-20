import sqlite3
import unittest

from test_ws_paper import quote
from ws_gates import Ablation,Monitor,GATES
from ws_paper import qualifies,DAY,MIN,STEP


class GateTests(unittest.TestCase):
    def db(self):
        db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        return db

    def test_inclusive_edges_and_strict_growth(self):
        m=dict(fall=.008,bounce=.0015,change=.00001,sustained=.6)
        self.assertTrue(qualifies(m))
        self.assertTrue(qualifies(dict(m,bounce=.006)))
        self.assertFalse(qualifies(dict(m,change=0)))
        self.assertTrue(qualifies(dict(m,sustained=0),False))
        self.assertFalse(qualifies(None,False))
        for gate,edit in zip(GATES,[dict(fall=.00799),dict(bounce=.00149),dict(bounce=.00601),
                                    dict(change=0),dict(sustained=.59)],strict=True):
            point=dict(m,**edit)
            self.assertFalse(qualifies(point))
            for name in GATES:
                self.assertEqual(Ablation(self.db(),name).matches(point),gate==name)

    def test_counts_are_per_gate_refresh_and_exclude_closed_session(self):
        feed=Monitor(self.db(),[])
        t=DAY+STEP
        for i in range(-900,5):
            x=t+1000*i
            feed.tick(quote(x,101 if i<-120 else 100 if i<0 else 100.25,demand=.48),x+5)
        c=feed.counts["SOL"]
        self.assertEqual(c["seen"],181)
        self.assertEqual(c["only_pressure"],1)
        self.assertEqual(c["pass"],0)
        x=2*DAY-65*MIN
        feed.tick(quote(x,100.25),x+5)
        self.assertEqual(c["seen"],181)

    def test_omitting_drop_still_needs_a_bounce_and_delayed_fill(self):
        base=Ablation(self.db(),"account23")
        nudge=Ablation(self.db(),"fall")
        feed=Monitor(self.db(),[base,nudge])
        t=DAY+STEP
        for i in range(-900,1):
            x=t+1000*i
            feed.tick(quote(x,100 if i<0 else 100.25,demand=.65),x+5)
        self.assertIsNone(base.state["pending"])
        self.assertIsNone(nudge.state["pos"])
        self.assertEqual(nudge.state["pending"]["t"],t)
        feed.tick(quote(t+1000,100.3,demand=.65),t+1005)
        self.assertIsNotNone(nudge.state["pos"])
        self.assertEqual(base.state["buys"],0)
