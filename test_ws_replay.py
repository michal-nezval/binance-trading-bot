import csv
import gzip
import sqlite3
import unittest
from contextlib import closing

from dynamic_archive import path
from dynamic_books import rebuild
from market import STEP, stamp
from spot_archive import DAY
from test_ws_paper import quote
from ws_basket_replay import merged
from ws_replay import Sample,ledger,stream
from ws_replay_audit import fill,verify,BUY,SELL
from types import SimpleNamespace


def event(ms,p,q,side="bid",initial=False):
    return ["binance","SOLUSDT",ms*1000,ms*1000+1000,"true" if initial else "false",side,p,q]


class ReplayTests(unittest.TestCase):
    def test_audit_multiple_levels_and_insufficient_depth(self):
        self.assertAlmostEqual(fill([(10,1),(20,2)],30,True),2)
        self.assertAlmostEqual(fill([(20,1),(10,2)],2,False),30)
        with self.assertRaises(ValueError):
            fill([(1,1)]*6,6,False)

    def test_audit_detects_false_stop_or_proceeds(self):
        snaps={t:SimpleNamespace(time=t+1,bids=[(99,2)],asks=[(100,2)])
               for t in (1000,2000,3000,4000)}
        row=dict(signal_ms=1000,entry_ms=2000,exit_signal_ms=3000,exit_ms=4000,
                 cost=100*BUY,proceeds=99*SELL,reason="Stop-loss",
                 net_usdt=99*SELL-100*BUY,gross_usdt=-1.)
        self.assertAlmostEqual(verify(row,snaps,10000)[0],-1.)
        for key,value in (("reason","Cíl"),("proceeds",100),("exit_ms",3000)):
            with self.assertRaises(ValueError):
                verify({**row,key:value},snaps,10000)

    def base(self):
        return ([event(900,100-i*.01,10,"bid",True) for i in range(100)]
                +[event(900,100.01+i*.01,20,"ask",True) for i in range(100)])

    def test_group_before_emit_and_keep_subsecond_updates(self):
        rows=self.base()+[event(1010,100,5),event(1010,99.99,2),event(1400,99.99,6),
                          event(2200,100,1),event(3000,100,0)]
        a,b=list(stream(rows,"SOLUSDT",3000))
        self.assertEqual(a["bids"][:2],[[100,5],[99.99,2]])
        self.assertEqual(b["bids"][:2],[[100,1],[99.99,6]])
        self.assertEqual(b["received"],2201)

    def test_coverage_gap_recovery_needs_known_top100(self):
        rows=self.base()+[event(1100,100,0),event(2000,98,1),event(3050,100,3),event(4000,100,0)]
        a,b=list(stream(rows,"SOLUSDT",4000))
        self.assertEqual(a["type"],"gap")
        self.assertEqual(b["bid"],100.)
        self.assertEqual(b["t"],3050)
        with self.assertRaises(ValueError):
            list(stream(rows[:-1],"SOLUSDT",4000))

    def test_receipt_not_exchange_time_orders_different_assets(self):
        first=[dict(t=1000,received=1040),dict(t=1200,received=1240)]
        second=[dict(t=1020,received=1030)]
        self.assertEqual([x["t"] for x in merged([first,second])],[1020,1000,1200])

    def test_pressure_control_keeps_thin_fill_limits(self):
        with closing(sqlite3.connect(":memory:")) as db,closing(sqlite3.connect(":memory:")) as ref:
            normal,control=Sample(db,2*DAY,True),Sample(ref,2*DAY,False)
            for i in range(-900,4):
                p=101 if i<-120 else 100 if i<0 else 100.25 if i<2 else 103.
                t=DAY+STEP+i*1000
                r=quote(t,p,demand=.5)
                r.update(buyers=500.,sellers=500.)
                for account in (normal,control):
                    account.tick(r,t+10)
            self.assertFalse(ledger(normal))
            entry,=ledger(control)
            self.assertGreater(entry[-1],0.)
            self.assertLess(entry[6],51.)

    def test_agreement_with_independent_snapshot_reconstruction(self):
        day="2022-01-01"
        file=path(day,"SOLUSDT",16)
        if not file.exists():
            self.skipTest("Optional historical sample missing")
        with gzip.open(file,"rt",encoding="ascii") as f:
            reader=csv.reader(f)
            next(reader)
            samples=list(stream(reader,"SOLUSDT",stamp(day)+16000))
        with gzip.open(file,"rt",encoding="ascii") as f:
            reader=csv.reader(f)
            next(reader)
            old=list(rebuild(reader,"SOLUSDT",[r["received"]+1 for r in samples]))
        self.assertGreater(len(samples),5)
        for r,s in zip(samples,old,strict=True):
            self.assertEqual([tuple(x) for x in r["bids"]],s.bids[:5])
            self.assertAlmostEqual(r["buyers"],s.depth(s.bids))
            self.assertAlmostEqual(r["sellers"],s.depth(s.asks))
