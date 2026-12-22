import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

import signals93 as s
import panel93 as p
from market import stamp


START=stamp("2025-08-31")
D=START+s.DAY
CUTS=D+np.arange(288,dtype=np.int64)*300000


def fixture():
    rng=np.random.default_rng(42)
    shape=(2880,len(s.ASSETS))
    data=np.zeros((*shape,18))
    prices=100*np.exp(rng.normal(0,.001,size=shape).cumsum(axis=0))
    data[:,:,:4]=prices[:,:,None]
    data[:,:,4]=1
    data[:,:,5]=prices
    data[:,:,6]=1
    buy=rng.integers(2,size=shape)
    data[:,:,7]=data[:,:,10]=prices*buy
    data[:,:,8]=data[:,:,9]=buy
    data[:,:,11]=prices*(1-buy)
    data[:,:,12]=prices**2
    data[:,:,13]=data[:,:,15]=data[:,:,10]
    data[:,:,14]=data[:,:,16]=data[:,:,11]
    data[:,:,17]=START*1000+np.arange(2880,dtype=np.int64)[:,None]*s.MINUTE+57_000_000
    closes={D-i*s.DAY:1000-i for i in range(1,201)}
    return data,closes


class Causal(unittest.TestCase):
    def setUp(self):
        self.data,self.closes=fixture()

    def test_batch_and_single_point(self):
        grid=s.features(self.data,START,CUTS,self.closes)
        self.assertEqual(len(set(s.FIELDS)),len(s.FIELDS))
        for i in (0,1,2,3,111,203,286,287):
            begin=int(CUTS[i])-s.DAY
            x=self.data[5*i:5*i+1440]
            row=s.features(x,begin,CUTS[i:i+1],self.closes)
            np.testing.assert_array_equal(grid[i],row[0])
        for k in (15,60):
            np.testing.assert_allclose(grid[:,:,s.FIELDS.index(f"r{k}")],
                                       grid[:,:,s.FIELDS.index(f"move_{k}m")],rtol=0,atol=1e-7)

    def test_future_shock_and_today_close(self):
        i=95
        before=s.features(self.data,START,CUTS,self.closes)
        self.data[1440+5*i:,:,:4]*=10
        self.closes[D]=0
        self.closes[D+s.DAY]=np.nan
        after=s.features(self.data,START,CUTS,self.closes)
        np.testing.assert_array_equal(before[:i+1],after[:i+1])
        self.assertFalse(np.array_equal(before[i+1],after[i+1]))
        self.data[1440+5*i:]=np.nan
        np.testing.assert_array_equal(before[:i+1],s.features(self.data,START,CUTS[:i+1],self.closes))

    def test_order_side_and_inactivity(self):
        self.data[1380:1440,1,4:]=0
        self.data[1380:1440,1,:4]=self.data[1379,1,3]
        result=s.features(self.data,START,CUTS[:1],self.closes)[0]
        def field(name):
            return result[:,s.FIELDS.index(name)]
        self.assertEqual(field("last_age_s")[0],3)
        self.assertEqual(field("last_age_s")[1],3600)
        self.assertEqual(field("btc_bull")[2],1)
        self.assertEqual(field("btc_bear")[2],0)
        self.assertEqual(field("concentration_1m")[0],1)
        self.assertEqual(field("buy_5s")[0]+field("sell_5s")[0],1)
        for name in ("concentration_1m","buy_5s","sell_5s","pressure_60m","active_fraction_60m"):
            self.assertEqual(field(name)[1],0)

    def test_reject_broken_clock_and_incomplete_context(self):
        for cuts in (CUTS[::2],CUTS+1000,CUTS[::-1],np.append(CUTS,D+s.DAY)):
            with self.assertRaises(ValueError):
                s.features(self.data,START,cuts,self.closes)
        self.data[1439,0,17]=D*1000
        with self.assertRaises(ValueError):
            s.features(self.data,START,CUTS,self.closes)
        del self.closes[D-89*s.DAY]
        with self.assertRaises(ValueError):
            s.background(D,self.closes)

    def test_strict_audit_gate(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(p.m,"OUT",Path(tmp)):
            path=Path(tmp)/"checks.json"
            path.write_text(json.dumps({"state":"running"}))
            with self.assertRaisesRegex(ValueError,"both quality"):
                p.verified()
            minute=Path(tmp)/"verified.json"
            minute.write_text(json.dumps(dict(sources=p.m.sources(),columns=p.m.COLUMNS,files={"a":"b"})))
            audit=Path(tmp)/"audit.json"
            audit.write_text(json.dumps({"manifest":p.m.digest(minute)}))
            book=Path(tmp)/"book-audit.json"
            book.write_text("{}")
            results={k:dict(state="checked",sha256=p.m.digest(f)) for k,f in
                     (("minutes",audit),("book",book))}
            path.write_text(json.dumps(dict(state="checked",results=results)))
            self.assertEqual(p.verified(),{"a":"b"})
            book.write_text("changed")
            with self.assertRaisesRegex(ValueError,"Unverified"):
                p.verified()

    def test_flow_aggregates_by_asset(self):
        grid=s.features(self.data,START,CUTS,self.closes)
        i=201
        for w in s.WINDOWS:
            end=1440+5*i
            k=5
            prices=self.data[end-w:end,k,3]
            buying=self.data[end-w:end,k,8].astype(bool)
            total=sum(prices)
            expected={"move":np.log(prices[-1]/prices[0]),
                      "pressure":(sum(prices[buying])-sum(prices[~buying]))/total,
                      "count_pressure":2*buying.mean()-1,"range":np.log(max(prices)/min(prices)),
                      "quote":np.log1p(total),"vs_vwap":prices[-1]/np.mean(prices)-1,
                      "concentration":sum((price/total)**2 for price in prices),
                      "largest_buy":max(prices[buying],default=0)/total,
                      "largest_sell":max(prices[~buying],default=0)/total}
            for name,val in expected.items():
                actual=grid[i,k,s.FIELDS.index(f"{name}_{w}m")]
                self.assertAlmostEqual(float(actual),val,places=6,msg=name)
