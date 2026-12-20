import json
import sqlite3
import unittest
from types import SimpleNamespace
from support25 import History,measure,allowed,FIELDS
from support25_replay import Filter
from support25_probe import observe
from support25_review import audit_levels
from ws_paper import MIN
from test_ws_paper import quote


def bids(top,qty=10):
    return [(top-i,qty) for i in range(20)]


class SupportTests(unittest.TestCase):
    def setUp(self):
        self.t=100000
        self.first=66000,bids(100)
        self.last=96000,bids(100)

    def test_equal_or_replenished(self):
        stats,rows=measure(self.first,(96000,bids(100,15)),[(70000000,400.,100)],self.t)
        self.assertEqual(stats["state"],"held")
        self.assertEqual(stats["initial"],stats["kept"])
        self.assertEqual(stats["sold"],400.)
        self.assertEqual(stats["lost"],0.)
        self.assertEqual(stats["covered"],0.)
        self.assertEqual(len(rows),5)
        self.assertTrue(allowed("held",stats["state"]))

    def test_same_price_only_and_capped_matching(self):
        stats,_=measure(self.first,(96000,bids(95)),[(70000000,5000.,100),(85000000,5000.,105)],self.t)
        self.assertEqual(stats["covered"],1000.)
        self.assertEqual(stats["sold"],5000.)
        self.assertEqual(stats["lost"],3900.)
        self.assertEqual(stats["state"],"faded")
        self.assertFalse(allowed("protect","faded"))
        self.assertTrue(allowed("base","faded"))

    def test_outside_top_twenty_is_unknown(self):
        stats,_=measure(self.first,(96000,bids(130)),[],self.t)
        self.assertEqual(stats["unseen"],stats["initial"])
        self.assertEqual((stats["lost"],stats["kept"],stats["state"]),(0,0,"unknown"))
        self.assertTrue(allowed("protect","unknown"))
        self.assertFalse(allowed("held","unknown"))

    def test_padding_is_not_trade_confirmation(self):
        stats,_=measure(self.first,(96000,bids(100,8)),[(97000000,500.,99),(65000000,100,100)],self.t)
        self.assertEqual(stats["sold"],0.)
        self.assertEqual(stats["covered"],298.)
        self.assertEqual(stats["state"],"untested")
        with self.assertRaises(ValueError):
            measure(self.first,self.last,[(97000001,50.,100)],self.t)
        with self.assertRaises(ValueError):
            measure(self.first,(96001,bids(100)),[],self.t)

    def test_partial_or_stale_book(self):
        h=History()
        for i in range(66000,100001,1000):
            h.book(i,bids(100))
        self.assertEqual(h.inspect(self.t)[0]["state"],"untested")
        h.book(104000,bids(100))
        self.assertEqual(h.inspect(104000)[0]["state"],"missing")
        with self.assertRaises(ValueError):
            h.inspect(100000)
        with self.assertRaises(ValueError):
            measure((66000,bids(100)[:5]),self.last,[],self.t)

    def test_reject_only_one_asset_for_a_minute(self):
        history=SimpleNamespace(inspect=lambda a,t:dict.fromkeys(FIELDS,0)|dict(state="faded"))
        db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        trial=Filter(db,"protect",history)
        for t,a in [(self.t,"SOL"),(self.t+1,"ADA"),(self.t+MIN-1,"SOL"),(self.t+MIN,"SOL")]:
            event=quote(t,a=a)
            event["flow"]=dict(ready=True,buy=2.,sell=1.)
            trial.request(event,{},"")
        self.assertEqual([x[1] for x in trial.checks],["SOL","ADA","SOL"])
        self.assertIsNone(trial.state["pending"])

    def test_crosscheck_independent_sales_index(self):
        sales=[(70000000,500.,100)]
        r,levels=measure(self.first,self.last,sales,self.t)
        r["signal"]=str(self.t)
        columns="price initial final kept sold padded covered lost unseen".split()
        rows=[dict(zip(columns,x)) for x in levels]
        index=[70000000],{100:[(70000000,500.)]}
        audit_levels(r,rows,index)
        rows[0]["sold"]=0.
        with self.assertRaises(ValueError):
            audit_levels(r,rows,index)

    def test_probe_ignores_stale_tape_and_resets_book(self):
        events=[dict(type="book",asset="ADA",t=t,received=t+100,bids=bids(100),sales=[],
                     flow=dict(ready=True,last=t-1000)) for t in range(66000,100001,1000)]
        events[-1]["flow"]["last"]=90000
        with self.assertRaises(ValueError):
            observe(map(json.dumps,events+[dict(counts={})]))
        events[-1]["flow"]["last"]=99000
        rows,_=observe(map(json.dumps,events+[dict(counts={"ADA":35})]))
        self.assertEqual(len(rows),1)
        events.insert(-1,dict(type="gap",asset="ADA"))
        with self.assertRaises(ValueError):
            observe(map(json.dumps,events+[dict(counts={})]))
