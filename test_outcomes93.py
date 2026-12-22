import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np

import outcomes93 as o
import audit_outcomes93 as audit
from test_fills93 import market


class Labels(unittest.TestCase):
    def setUp(self):
        self.market=market((1,100,100,0),(3,100,10,0),(6,100,30,1),
                           (7,105,30,1),(8,95,100,1),(1406,100,10,0),risk=6)
        self.q=np.zeros(1440)
        self.q[[1,3,1406]]=[10000,1000,1000]

    def test_triangular_map(self):
        buy=o.I.astype(np.int16)
        sell=(o.J+1).astype(np.int16)
        np.testing.assert_array_equal(o.position(buy,sell),np.arange(len(o.I)))
        for i,j in [(-1,1),(0,0),(1,1),(1,0),(100,o.N+1),(0.,5)]:
            with self.assertRaises(ValueError):
                o.position(i,j)

    def test_states_and_forced_sale(self):
        packed=o.pack(self.market,self.q)
        for k,name in enumerate(o.SCENARIOS):
            grid=self.market.alternatives(name)
            np.testing.assert_array_equal(packed["net"][k],grid.net[o.I,o.J])
            self.assertTrue(np.isnan(packed["net"][k,o.position(1,2)]))
            self.assertEqual(packed["finish"][k,o.position(1,2)],o.MISSING)
            self.assertEqual(packed["net"][k,o.position(0,2)],packed["net"][k,o.position(0,o.N)])
        self.assertEqual(packed["finish"][0,-1],o.RESIDUAL)
        self.assertEqual(packed["net"][0,-1],-packed["paid"][0,-1])
        self.assertEqual(packed["finish"][1,-1],o.MISSING)
        self.assertEqual(packed["deadline"][0,0],7)
        with self.assertRaises(AssertionError):
            o.pack(self.market,self.q*0.5)

    def test_hash_and_cache_binding(self):
        data=o.pack(self.market,self.q)
        with tempfile.TemporaryDirectory() as tmp,patch.object(o,"ROOT",Path(tmp)), \
                patch.object(o,"calculate",return_value=data) as calculate:
            job=("2026-03-01","BTC",("a","b",123),{"code":"v1"})
            meta=o.build(job)
            self.assertEqual(meta,o.build(job))
            self.assertEqual(calculate.call_count,1)
            actual=o.read(*job[:2],meta)
            for name in actual:
                np.testing.assert_array_equal(actual[name],data[name])
            with o.shard(*job[:2]).open("ab") as out:
                out.write(b"changed")
            with self.assertRaises(ValueError):
                o.read(*job[:2],meta)
            o.build(job)
            self.assertEqual(calculate.call_count,2)
            o.build((*job[:3],{"code":"v2"}))
            self.assertEqual(calculate.call_count,3)

    def test_independent_minute_check(self):
        x=np.zeros((1440,18))
        x[:,:4]=[100,110,90,100]
        x[:,3]=self.market.close
        x[:,5]=x[:,7]=self.q
        x[:,4]=x[:,9]=self.q/100
        x[6:9,4]=[30,30,100]
        x[6:9,5]=[3000,3150,9500]
        data=o.pack(self.market,self.q)
        settled,missing,residual=audit.check_day(x,data)
        self.assertEqual(settled+missing+residual,len(o.SCENARIOS)*len(o.I))
        # With three minutes of latency the risk order at 00:07 misses the last
        # sell at 00:08. Every later request collapses to this one exit.
        self.assertEqual(residual,2+o.N-1)
        profile={}
        audit.residual_profile(data,"ETH",profile)
        self.assertEqual(profile["ETH","normal"]["earliest_request_failed"],1)
        self.assertEqual(profile["ETH","normal"]["entries_affected"],1)
        self.assertEqual(profile["ETH","late"]["requests"],o.N-1)
        self.assertEqual(profile["ETH","late"]["distinct_exits"],1)
        for field,value in (("deadline",20),("net",50),("finish",6),("finish",-1),("finish",-2)):
            bad={**data,field:data[field].copy()}
            bad[field][0,0]=value
            with self.subTest(field=field,value=value),self.assertRaises(ValueError):
                audit.check_day(x,bad)
