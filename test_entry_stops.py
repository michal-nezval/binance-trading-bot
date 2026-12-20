import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import entry_stops as es
import liquidity
from market import STEP,RateLimit
from reversal import Portfolio, Snapshot
from test_liquidity import quote


def seconds(start,end,prices):
    rows=[]
    for t in range(start,end,1000):
        price=prices.get(t,100)
        rows.append([t,100,100,price,100,1,t+999,100,1])
    return rows


class EntryStopTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE liquidity(id INTEGER PRIMARY KEY,state TEXT);
            CREATE TABLE quotes(asset,t,l);
            CREATE TABLE fills(t,asset,side,qty,value,pnl,reason,depth,account);
        """)
        self.slot=10*STEP
        self.entry=self.slot+5400
        self.pos=dict(entry=self.entry,stop=92.,deadline=self.slot+16*STEP,cost=100.,qty=1.)
        self.price=[["BTC",100.,0.,0.,[],88.]]
        self.state=dict(start=STEP,decision=self.slot,cash=9900.,positions={"BTC":self.pos})
        self.put(1)

    def put(self,account):
        self.db.execute("INSERT OR REPLACE INTO liquidity VALUES(?,?)",(account,json.dumps(self.state)))

    def test_expired_quarter_uses_new_bid_only(self):
        t=self.slot+2*STEP
        self.db.execute("INSERT INTO quotes VALUES('BTC',?,88.)",(self.slot,))
        data=seconds(self.slot+6000,self.slot+STEP,{self.slot+8000:88})
        with patch("market.get",return_value=data) as get:
            checks=es.collect(self.db,[],t,t+1000)
        get.assert_called_once_with("klines",symbol="BTCUSDT",interval="1s",startTime=self.slot+6000,
                                    endTime=self.slot+STEP-1,limit=894)
        snap=quote(21)
        snap.low=98.
        snap.bids=[(98.,2.)]
        state=liquidity.account_step(self.db,{"BTC":snap},t+10000,1,{},entry_checks=checks)
        self.assertFalse(state["positions"])
        when,reason,value=self.db.execute("SELECT t,reason,value FROM fills").fetchone()
        self.assertEqual((when,reason),(t+10000,"Stop-loss"))
        self.assertAlmostEqual(value,98*(1-liquidity.FEE)*(1-liquidity.BUFFER))
        self.assertEqual(self.db.execute("SELECT hit,observed FROM entry_checks").fetchone(),(self.slot+8000,when))

    def test_shared_download_tracks_each_entry_and_excludes_unfinished_second(self):
        self.pos["entry"]=self.slot+8800
        self.put(2)
        raw=seconds(self.slot+6000,self.slot+12000,{self.slot+8000:91})
        raw[4][3]=80
        raw[4][5]=raw[4][7]=raw[4][8]=0
        with patch("market.get",return_value=raw) as get:
            results=es.collect(self.db,self.price,self.slot,self.slot+12999)
        self.assertEqual(get.call_count,1)
        self.assertEqual(results[1,"BTC",self.entry].status,"hit")
        later=results[2,"BTC",self.slot+8800]
        self.assertEqual((later.first,later.until,later.status,later.low),
                         (self.slot+9000,self.slot+12000,"clear",100))

    def test_no_request_for_safe_or_same_second(self):
        with patch("market.get") as get:
            self.assertFalse(es.collect(self.db,self.price,self.slot,self.entry+50))
            self.price[0][-1]=92.1
            self.assertFalse(es.collect(self.db,self.price,self.slot,self.slot+12000))
            get.assert_not_called()

    def test_revised_stop_not_retroactive(self):
        p=dict(self.pos,stop_raised=self.slot+9000,prior_stop=90.)
        trades=[(self.slot+k,91.) for k in (5000,6000,9000,10000)]
        self.assertIsNone(es.verify(p,91.,self.slot+10000,trades).hit)
        self.assertEqual(es.verify(p,91.,self.slot+11000,trades).hit,self.slot+10000)
        trade=[(self.slot+8000,89.)]
        self.assertEqual(es.verify(p,89.,self.slot+11000,trade).hit,self.slot+8000)

    def test_partial_buy_persists_both_thresholds(self):
        self.pos.update(retry=dict(left=90.,id=1),stop=90.)
        snap=quote(21)
        snap.time=self.slot+65000
        fill=liquidity.retry_partial(self.state,"BTC",snap,snap.time)
        self.assertEqual(fill[1],"BUY")
        self.put(1)
        raw=seconds(self.slot+6000,self.slot+70000,{snap.time:91,snap.time+1000:91})
        with patch("market.get",return_value=raw):
            check=es.collect(self.db,self.price,self.slot,self.slot+70000)[1,"BTC",self.entry]
        self.assertEqual(check.hit,snap.time+1000)
        self.assertEqual(self.pos["prior_stop"],90.)
        self.assertGreater(self.pos["stop"],91.)

    def test_snapshot_rejects_reversal_of_time_even_with_higher_id(self):
        t=self.slot+65000
        liquidity.account_step(self.db,{"BTC":quote(1)},t,1,{})
        with self.assertRaisesRegex(ValueError,"Čas snímku"):
            liquidity.account_step(self.db,{"BTC":quote(2)},t-1,1,{})

    def test_verify_before_fetching_book_and_commit_report(self):
        self.db.commit()
        observed=self.slot+12000
        bar=Snapshot(self.slot,10000,10000,10000,(),(),None)
        raw=seconds(self.slot+6000,observed,{self.slot+8000:90})
        snap=quote(2)
        snap.time=observed+1200
        calls=[]
        def verify(*args,**kwargs):
            calls.append("seconds")
            return raw
        def read(*args):
            calls.append("book")
            return snap
        with tempfile.TemporaryDirectory() as tmp, patch("market.get",side_effect=verify), \
                patch("liquidity.ASSETS",("BTC",)), patch("liquidity.read",side_effect=read), \
                patch("market.current_time",return_value=snap.time+500):
            result=liquidity.record(self.db,(Portfolio(),bar,self.price,None,observed,{}),Path(tmp))
            self.assertEqual(result["entryChecks"],[1,1,0])
            self.assertIn("hit",(Path(tmp)/"entry-checks.csv").read_text())
        self.assertEqual(calls,["seconds","book"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM liquidity").fetchone()[0],22)
        self.assertEqual(self.db.execute("SELECT t,reason FROM fills").fetchall(),[(snap.time+500,"Stop-loss")])

    def test_incomplete_or_invalid_seconds_are_not_evidence(self):
        raw=seconds(self.slot+6000,self.slot+12000,{self.slot+8000:89})
        for i,bad in ((0,0),(6,0),(3,-1),(5,0),(8,None)):
            changed=[r[:] for r in raw]
            changed[-1][i]=bad
            with patch("market.get",return_value=changed):
                result=es.collect(self.db,self.price,self.slot,self.slot+12000)
            self.assertEqual(result[1,"BTC",self.entry].status,"unverified")
        self.pos["retry"]=dict(left=100.,id=1)
        with patch("market.get",return_value=raw[:-1]):
            check=es.collect(self.db,self.price,self.slot,self.slot+12000)[1,"BTC",self.entry]
        self.assertFalse(es.record(self.db,1,"BTC",self.slot+13000,self.pos,check))
        self.assertNotIn("retry",self.pos)
        self.assertNotIn("entry_checked",self.pos)
        with patch("market.get",side_effect=RateLimit(90)),self.assertRaises(RateLimit):
            es.collect(self.db,self.price,self.slot,self.slot+12000)

    def test_incomplete_window_does_not_prevent_current_stop(self):
        with patch("market.get",side_effect=OSError("offline")):
            checks=es.collect(self.db,self.price,self.slot,self.slot+12000)
        snap=quote(3)
        snap.bids=[(89.,10.)]
        state=liquidity.account_step(self.db,{"BTC":snap},self.slot+16000,1,{},entry_checks=checks)
        self.assertFalse(state["positions"])
        self.assertEqual(self.db.execute("SELECT reason FROM fills").fetchone(),("Stop-loss",))
