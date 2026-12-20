import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import liquidity as l
import market
from market import STEP
from reversal import Portfolio, Snapshot


def quote(seq=1):
    return l.Snapshot("BTC",20*STEP+5000,seq,[(99.99,300)],[(100,1),(100.01,300)],
                      3_000_000,1_400_000,1000,99.5)


class DepthTests(unittest.TestCase):
    def test_repeated_stop_keeps_reduction_on_next_snapshot(self):
        import json
        day=8*86400000
        state={"cash":9900.,"positions":{"BTC":{"qty":1.,"cost":100.,"stop":90.,
               "entry":day,"deadline":day+10*STEP}},"stop_days":{"BTC":1}}
        l.settle(state,{"BTC":quote(1)},[],day+STEP,{"BTC"},stop_days=state["stop_days"])
        state=json.loads(json.dumps(state))
        self.assertEqual(state["stop_days"],{"BTC":8})
        cash=state["cash"]
        l.settle(state,{"BTC":quote(2)},["BTC"],day+2*STEP,
                 rsi_values={"BTC":50},limits={"BTC":5000.},stop_days=state["stop_days"])
        self.assertAlmostEqual(state["positions"]["BTC"]["cost"],.05*cash)

    def test_quick_exit_needs_enough_bids_at_the_target_and_respects_protection(self):
        b=quote()
        b.bids=[(99.99,.5),(99.98,300)]
        pos=dict(quick_profit=True,qty=1.,take=99.99,deadline=25*STEP)
        self.assertAlmostEqual(l.sale_quantity(pos.copy(),b,b.time,True),.2)
        self.assertEqual(l.sale_quantity(dict(pos,take=99.98),b,b.time,True),1.)
        for change,why,amount in ((dict(switch=True),"Uvolnění pro původní signál",.2),
                                  (dict(reason="Stop-loss"),"Stop-loss",1.)):
            trial=dict(pos,take=99.98,**change)
            self.assertEqual(l.sale_quantity(trial,b,b.time,True),amount)
            self.assertEqual(trial["reason"],why)

    def test_sweep_both_sides_and_partial(self):
        qty,cost=l.sweep([(100,1),(110,1)],155,True)
        self.assertAlmostEqual(qty,1.5)
        self.assertAlmostEqual(cost,155)
        self.assertEqual(l.sweep([(100,1),(90,2)],5,False),(3,280))

    def test_capacity_and_spread(self):
        s=quote()
        self.assertAlmostEqual(s.capacity(),2999.7)
        qty,amount=l.fill_buy(s,2000)
        self.assertAlmostEqual(amount,2000)
        self.assertLess(qty,20)
        s.volume=75_000
        self.assertAlmostEqual(s.capacity(),100)
        s.bids=[(99,200)]
        self.assertIsNone(l.fill_buy(s,2000))
        s.bids=[(99.99,.1)]
        self.assertIsNone(l.fill_buy(s,2000))

    def test_levels(self):
        for rows in [[],[["nan","10"]],[[100,0]],[[1,2],[1,1]],[[2,1],[1,2]]]:
            with self.assertRaises(ValueError):
                l.levels(rows,1)

    def test_partial_liquidation_skips_duplicate_book(self):
        s=quote()
        state=dict(cash=10000,positions={})
        books=dict(BTC=s)
        l.settle(state,books,["BTC"],s.time)
        s.bids=[(90,1)]
        out=l.settle(state,books,[],s.time+60_000)
        self.assertEqual(out[0][2],1)
        self.assertTrue(state["positions"])
        self.assertFalse(l.settle(state,books,[],s.time+70_000))
        s.update_id+=1
        s.bids=[(89,100)]
        out.extend(l.settle(state,books,[],s.time+80_000))
        self.assertFalse(state["positions"])
        self.assertAlmostEqual(state["cash"],10000+sum(r[4] for r in out))

    def test_live_only_uses_witnessed_signal_once(self):
        boundary=20*STEP
        with tempfile.TemporaryDirectory() as tmp, closing(market.connect(Path(tmp)/"db")) as db, \
                patch("liquidity.ASSETS",("BTC",)), patch("liquidity.read") as read, \
                patch("market.current_time") as clock:
            db.execute("CREATE TABLE quotes(asset TEXT,l REAL,t INTEGER)")
            def run(t,seq):
                read.return_value=quote(seq)
                read.return_value.time=t
                clock.return_value=t
                bar=Snapshot(t//STEP*STEP,10000,10000,10000,(),(),None)
                seen={("BTC",boundary):boundary-15_000}
                return l.record(db,(Portfolio(),bar,None,None,None,seen),Path(tmp))
            self.assertEqual(run(boundary-30_000,1)["count"],0)
            self.assertEqual(run(boundary+5_000,2)["count"],1)
            self.assertEqual(len(run(boundary+65_000,3)["events"]),1)
            with self.assertRaises(ValueError):
                run(boundary+70_000,3)
            snapshot=run(boundary+16*STEP+10_000,4)
            self.assertEqual(snapshot["count"],0)
            self.assertLess(snapshot["cash"],10000)
            self.assertEqual(len(snapshot["events"]),2)

    def test_replayed_signal_cannot_create_depth_trade(self):
        boundary=20*STEP
        with tempfile.TemporaryDirectory() as tmp, closing(market.connect(Path(tmp)/"db")) as db, \
                patch("liquidity.ASSETS",("BTC",)), patch("liquidity.read",return_value=quote()), \
                patch("market.current_time",return_value=boundary+5000):
            bar=Snapshot(boundary,10000,10000,10000,(),(),None)
            result=l.record(db,(Portfolio(),bar,None,None,None,{}),Path(tmp))
            self.assertFalse(result["events"])
            self.assertEqual(result["cash"],10000)

class StagedTests(unittest.TestCase):
    def test_partial_exits_do_not_change_reference_account(self):
        for staged in (False,True):
            s = quote()
            state = dict(cash=10000,positions={})
            l.settle(state,{"BTC":s},["BTC"],s.time,staged=staged)
            end = state["positions"]["BTC"]["deadline"]
            events=[]
            for minute in [9,8,7,6,5]:
                s.update_id+=1
                events += l.settle(state,{"BTC":s},[],end-minute*60000,staged=staged)
            self.assertEqual(len(events),5 if staged else 0)
            s.update_id+=1
            events+=l.settle(state,{"BTC":s},[],end,staged=staged)
            self.assertFalse(state["positions"])
            self.assertAlmostEqual(state["cash"],10000+sum(r[4] for r in events))

    def test_staged_stop_has_priority(self):
        s=quote()
        state=dict(cash=10000,positions={})
        l.settle(state,{"BTC":s},["BTC"],s.time,staged=True)
        s.update_id+=1
        out=l.settle(state,{"BTC":s},[],s.time+60000,["BTC"],staged=True)
        self.assertEqual(out[0][-1],"Stop-loss")
        self.assertFalse(state["positions"])

    def test_staged_exit_starts_earlier_when_thin(self):
        s=quote()
        pos=dict(qty=10,deadline=30*60000)
        self.assertEqual(l.sale_quantity(pos,s,0,True),0.)
        s.volume=20_000
        self.assertGreater(l.sale_quantity(pos,s,0,True),0.)
        self.assertLess(l.sale_quantity(pos,s,0,True),2.)
        self.assertEqual(l.sale_quantity(pos,s,29*60000,True),10.)

class MarkTests(unittest.TestCase):
    def test_partial_sale_cannot_reuse_consumed_bids(self):
        s=quote()
        s.bids=[(100,1),(90,2)]
        state=dict(cash=9800,positions={"BTC":{"qty":2}})
        events=[["BTC","SELL",1,100,0,"partial"]]
        risk=l.measure(state,{"BTC":s},events,1)
        self.assertAlmostEqual(risk["mark"],9800+180*(1-l.FEE)*(1-l.BUFFER))
        self.assertAlmostEqual(risk["worst"],1-risk["mark"]/10000)
        s.bids=[(100,2)]
        previous=risk["worst"]
        risk=l.measure(state,{"BTC":s},events,2)
        self.assertIsNone(risk["mark"])
        self.assertIsNone(risk["drawdown"])
        self.assertEqual(risk["missed"],1)
        self.assertEqual(risk["worst"],previous)

    def test_peak_survives_reload(self):
        import json
        state=dict(cash=11000,positions={})
        l.measure(state,{},[],100)
        reloaded=json.loads(json.dumps(state))
        reloaded["cash"]=9900
        risk=l.measure(reloaded,{},[],200)
        self.assertEqual(risk["start"],100)
        self.assertAlmostEqual(risk["drawdown"],.10)
        reloaded["cash"]=12000
        risk=l.measure(reloaded,{},[],300)
        self.assertAlmostEqual(risk["worst"],.10)
        self.assertEqual(risk["drawdown"],0.)
