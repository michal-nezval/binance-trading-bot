import json
import sqlite3
import unittest
from unittest.mock import patch

import liquidity
from flow import FlowPortfolio, WINDOW, current_signal
from market import STEP, Bar
from spot_archive import DAY
from test_liquidity import quote


def history(multiplier=4):
    seq = [(Bar(i*STEP,100,100,100,100),1_000_000,510_000) for i in range(WINDOW)]
    seq.append((Bar(DAY,100,100,90,90),1_000_000*multiplier,200_000))
    return seq


class FlowTests(unittest.TestCase):
    def test_denominator_excludes_signal_bar(self):
        self.assertEqual(current_signal("BTC",history()), (4.,DAY+2*STEP))
        self.assertEqual(current_signal("BTC",history(3.99)),(3.99,None))
        with self.assertRaises(ValueError):
            current_signal("BTC",history()[1:])

    def test_fresh_only_and_halt(self):
        p=FlowPortfolio(assets=("BTC",))
        for bar,v,b in history()[:-1]:
            p.advance({"BTC":bar},{"BTC":(v,b)})
        p.skip_halt(DAY)
        self.assertFalse(p.past)
        self.assertEqual(p.totals,{"BTC":0.})
        p.advance({"BTC":Bar(2*DAY,100,100,10,10)},{},closed=False)
        self.assertFalse(p.pending)

    def test_unclosed_trigger_cannot_be_acted_on(self):
        p=FlowPortfolio(assets=("BTC",))
        for bar,v,b in history():
            p.advance({"BTC":bar},{"BTC":(v,b)},closed=bar.t<DAY)
        self.assertFalse(p.pending)

    def test_budget_uses_waiting_bar_not_future_volume(self):
        p=FlowPortfolio(assets=("BTC",))
        for bar,v,b in history():
            p.advance({"BTC":bar},{"BTC":(v,b)})
        p.advance({"BTC":Bar(DAY+STEP,90,90,90,90)},{"BTC":(150_000,1000)})
        s=p.advance({"BTC":Bar(DAY+2*STEP,91,92,90,91)},{"BTC":(100,50)})
        self.assertAlmostEqual(s.positions[0].basis,200*p.plan.costs.buy)
        self.assertFalse(s.pending)

    def test_bad_turnover(self):
        p=FlowPortfolio(assets=("BTC",))
        with self.assertRaises(ValueError):
            p.advance({"BTC":Bar(0,100,100,100,100)},{"BTC":(100,110)})

    def test_independent_signal_and_restart(self):
        db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE liquidity(id INTEGER PRIMARY KEY,state TEXT)")
        db.execute("CREATE TABLE quotes(asset TEXT,l REAL,t INTEGER)")
        db.execute("CREATE TABLE fills(t,asset,side,qty,value,pnl,reason,depth,account)")
        def run(account, seq, t, due=None):
            s=quote(seq)
            s.due=due
            with db,patch("liquidity.ASSETS",("BTC",)):
                return liquidity.account_step(db,{"BTC":s},t+1000,account,{})
        run(2,1,DAY-STEP)
        state=run(2,2,DAY+STEP,DAY+2*STEP)
        self.assertEqual(state["targets"],["BTC"])
        self.assertFalse(run(1,2,DAY+2*STEP)["positions"])
        self.assertEqual(len(run(2,3,DAY+2*STEP)["positions"]),1)
        with self.assertRaisesRegex(ValueError,"Čas snímku"):
            run(2,4,DAY+2*STEP)
        self.assertEqual(len(run(2,4,DAY+2*STEP+60_000)["positions"]),1)
        self.assertEqual(db.execute("SELECT account,side FROM fills").fetchall(),[(2,"BUY")])
        self.assertAlmostEqual(run(1,5,DAY+3*STEP)["cash"],10000)
        self.assertFalse(run(2,5,DAY+19*STEP)["positions"])
        self.assertEqual(run(2,6,DAY+20*STEP,DAY+21*STEP)["due"],DAY+2*STEP)

class StressTests(unittest.TestCase):
    def test_minute_drawdown_captures_temporary_loss_and_reconciles(self):
        from flow_stress import Stress, slices
        bars=[(100,100,100,100,1_000_000,100,10_000)]*61
        bars[12]=(100,100,94,94,950_000,95,10_000)
        marks=[0.]*len(bars)
        pnl,spent,unfinished=slices(bars,1000,Stress("fixed",60,.0005,.02),marks)
        self.assertAlmostEqual(spent,1000)
        self.assertFalse(unfinished)
        self.assertLess(marks[12],-60)
        self.assertAlmostEqual(marks[-1],pnl)
        self.assertGreater(marks[-1],-4)

    def test_reserve_catches_thin_end_of_session(self):
        from flow_stress import Stress, slices
        full=(100,100,100,100,1_000_000,100,10_000)
        dry=(100,100,100,100,0,100,0)
        series=[full]*58 + [dry]*3
        _,_,unfilled=slices(series,1000,Stress("fixed",60,.0005,.02))
        self.assertTrue(unfilled)
        pnl,spent,unfilled=slices(series,1000,Stress("adaptive",60,.0005,.02,adaptive=True))
        self.assertFalse(unfilled)
        self.assertAlmostEqual(spent,1000)
        self.assertAlmostEqual(pnl,1000*(.9985005/1.0015005-1))
        # A long unexpected halt is not solvable with the two-minute cushion.
        _,_,unfilled=slices([full]*55+[dry]*6,1000,Stress("adaptive",60,.0005,.02,adaptive=True))
        self.assertTrue(unfilled)

    def test_no_fill_with_no_volume(self):
        from flow_stress import Stress,slices
        series=[(100,100,100,100,0,100,0)]*61
        self.assertEqual(slices(series,1000,Stress("adaptive",60,.0005,.02,adaptive=True)),(0,0,False))

class PeerTests(unittest.TestCase):
    def test_extra_trigger_requires_volume_and_intraday_window(self):
        a,b = quote(),quote()
        books = {"BTC":a,"ETH":b}
        a.hourly,b.hourly = -.05,.04
        a.ratio = 3.9
        self.assertEqual(liquidity.peer_targets(books,STEP),[])
        a.ratio = 4
        self.assertEqual(liquidity.peer_targets(books,STEP),["BTC"])
        self.assertEqual(liquidity.peer_targets(books,91*STEP),[])
        b.hourly = -.05
        self.assertFalse(liquidity.peer_targets(books,STEP))
        a.due = 2*STEP
        self.assertEqual(liquidity.peer_targets(books,STEP),["BTC"])

    def test_limit_is_frozen_at_signal(self):
        db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE liquidity(id INTEGER PRIMARY KEY,state TEXT)")
        db.execute("CREATE TABLE quotes(asset TEXT,l REAL,t INTEGER)")
        db.execute("CREATE TABLE fills(t,asset,side,qty,value,pnl,reason,depth,account)")
        def run(seq, t, cap):
            s=quote(seq)
            s.ratio=5
            s.due=DAY+2*STEP
            s.reserve=cap
            with db,patch("liquidity.ASSETS",("BTC",)):
                return liquidity.account_step(db,{"BTC":s},t+1000,4,{})
        run(1,DAY-STEP,500)
        state=run(2,DAY+STEP,100)
        self.assertEqual(state["targets"],["BTC"])
        pos=run(3,DAY+2*STEP,10000)["positions"]["BTC"]
        self.assertAlmostEqual(pos["cost"],100*liquidity.RULES.costs.buy)
