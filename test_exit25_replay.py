import sqlite3
import unittest

from exit25_replay import Timed,Shadow,MIN
from test_paper25 import event
from ws_paper import DAY


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.t=DAY+MIN

    def open(self,rule):
        trial=Timed(self.db,rule)
        trial.processed=self.t
        trial.buy(event(self.t))
        return trial,Shadow(rule,trial.state)

    def mark(self,trial,shadow,elapsed,price,buy=40,ready=True):
        t=self.t+elapsed
        r=event(t,price,buy=buy)
        r['flow']['ready']=ready
        trial.processed=t+10
        trial.decide(r)
        shadow.advance(r,trial.processed)

    def test_sells_after_both_clocks_with_same_pnl(self):
        a,b=self.open('5m')
        self.mark(a,b,5*MIN-1,100.1)
        self.assertNotIn('exit',a.state['pos'])
        self.mark(a,b,5*MIN,100.1)
        self.assertEqual(a.state['pos']['reason'],'5m')
        self.mark(a,b,5*MIN+1000,101.)
        self.assertFalse(b.sale)
        self.mark(a,b,5*MIN+1800,100.2)
        self.assertAlmostEqual(b.net,a.state['cash']-10000)
        self.assertEqual(b.sale,(self.t+5*MIN+1800,'5m'))

    def test_conditional_requires_both_reasons_once(self):
        a,b=self.open('weak15')
        self.mark(a,b,15*MIN,99.9,buy=70)
        self.mark(a,b,15*MIN+1000,99.8,buy=30)
        self.assertNotIn('exit',a.state['pos'])
        self.assertNotIn('exit',b.state['pos'])

    def test_conditional_rejects_stale_flow(self):
        a,b=self.open('weak15')
        self.mark(a,b,15*MIN,99.8,ready=False)
        self.assertNotIn('exit',a.state['pos'])

    def test_conditional_sells_when_weak(self):
        a,b=self.open('weak15')
        self.mark(a,b,15*MIN,99.8)
        self.assertEqual(a.state['pos']['reason'],'weak15')
        self.assertEqual(b.state['pos']['reason'],'weak15')

    def test_standard_stop_preempts_timer(self):
        a,b=self.open('15m')
        self.mark(a,b,15*MIN,98.6)
        self.assertEqual(a.state['pos']['reason'],'Stop-loss')
        self.assertEqual(b.state['pos']['reason'],'Stop-loss')

    def test_gap_cannot_move_timer_past_checkpoint(self):
        a,b=self.open('30m')
        self.mark(a,b,30*MIN+15001,99.8)
        self.assertNotIn('exit',a.state['pos'])
