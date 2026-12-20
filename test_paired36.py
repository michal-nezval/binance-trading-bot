import tempfile
import unittest
from pathlib import Path

from paired36 import snapshot,connection,fill,recoverable,FEE,requests
from priority36 import wanted
from windows33 import ledger
from replay37 import verify_levels


class Coverage(unittest.TestCase):
    def test_priority_list_is_unique_and_bounded(self):
        jobs = wanted()
        self.assertEqual(len(jobs),len(set(jobs)))
        self.assertTrue(all(j[3] in ("orderbook","trades","agg") for j in jobs))
        for day,h,a,kind in jobs:
            if kind=="orderbook" and h==0:
                self.assertIn((day,0,a,"trades"),jobs)
                self.assertIn((day,0,a,"agg"),jobs)
        self.assertEqual(set(requests(ledger("USDC"))),{j for j in jobs if j[3]=="orderbook"})

    def test_changes_only_requires_observed_support(self):
        ok = dict(snapshots=0,updates=9,invalid=0,reversed=0,breaks=0)
        self.assertTrue(recoverable(ok))
        for k in ("invalid","reversed","breaks","excluded_due_to_trade_gap","snapshots"):
            self.assertFalse(recoverable({**ok,k:1}))
        with connection() as c, tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"test.parquet"
            c.execute("""create table levels(event_type varchar,received_time bigint,
                            event_time bigint,side varchar,price double,quantity double)""")
            changes = [
                (0,"bid",90,5),(0,"ask",110,5),(0,"bid",99,5),(0,"ask",101,5),
                (1,"bid",99,4),(1,"ask",101,4),
                (2,"bid",99,0),(2,"ask",99,4),
                (3,"ask",101,0),(3,"ask",99,0),(3,"bid",101,4),
                (4,"bid",101,0),(4,"ask",101,3),(4,"bid",99,3),
                (5,"ask",101,0),(5,"ask",100,4)]
            c.executemany("insert into levels values (?,?,?,?,?,?)",
                [("snapshot" if not t else "update",t*1000000,t,side,p,q) for t,side,p,q in changes])
            c.execute("copy levels to ? (format parquet)",[str(path)])
            control = snapshot(c,path,[1,4,5])
            sparse = snapshot(c,path,[1,4,5,5000],mode="updates")
            self.assertEqual(sparse[1]["state"],"unsupported")
            self.assertEqual(sparse[4]["asks"],[(101,3)])
            self.assertEqual(sparse[5]["asks"],[(100,4)])
            self.assertEqual(sparse[5000]["state"],"stale")
            self.assertEqual(verify_levels(control[4],sparse[4]),("matched",2))
            self.assertEqual(verify_levels(control[5],sparse[5]),("matched",2))
            sparse[4]["bids"][0]=(99,1)
            with self.assertRaises(ValueError):
                verify_levels(control[4],sparse[4])

    def test_fees_and_partial_inventory(self):
        b = dict(state="ok",bids=[(99,2)],asks=[(101,2)],spread=200.,age=40,mid=100.)
        trade = fill(125,b,b)
        self.assertAlmostEqual(trade["net"],125*(99*(1-FEE)/101/(1+FEE)-1))
        self.assertAlmostEqual(trade["net"],trade["gross_mid"]-trade["fee_effect"]-trade["depth_effect"])
        self.assertEqual(fill(125,b,dict(b,bids=[(99,.1)]))["state"],"partial_sale")
        self.assertEqual(fill(125,dict(b,asks=[(101,.1)]),b)["state"],"partial_buy")
        self.assertEqual(fill(125,dict(state="stale"),b)["state"],"stale")
