import unittest

import numpy as np

from dynamic_endpoints import gates
from dynamic_endpoint_fills import execute
from liquidity import Snapshot
from market import STEP,stamp
from book_dynamics import MINUTE,EARLY_EXIT


class EndpointTests(unittest.TestCase):
    day="2023-01-01"
    base=stamp(day)

    def book(self,i,bid=100.,budget=50000.):
        return Snapshot("SOL",self.base+i*MINUTE+10000,i,[(bid,budget/bid)],
                        [(bid+.01,500.)],1e6,5e5,500,bid,reserve=1e5)

    def test_endpoints_allow_interruption_but_require_all_three_observations(self):
        due=self.base+STEP
        prior=[[self.base+i*MINUTE+10000,self.base+i*MINUTE+9000,i,b,d] for i,b,d in
               ((12,100.,1000),(13,99.,500),(14,100.,1100))]
        self.assertEqual(gates(prior,due,self.book(15)),("weak",True))
        prior[1][4]=0
        self.assertEqual(gates(prior,due,self.book(15)),("missing",False))
        self.assertEqual(gates(prior[:2],due,self.book(15)),("missing",False))
        prior[1][4]=800
        prior[2][4]=1000
        self.assertEqual(gates(prior,due,self.book(15)),("weak",False))

    def test_hour_review_waits_for_new_snapshots(self):
        pre=[self.book(i,budget=d) for i,d in zip((12,13,14),(40000.,30000.,60000.))]
        seq=pre+[self.book(i,100. if i==15 else 99.) for i in range(15,81)]
        args=(np.ones((6,96))*1e6,np.ones((100,8))*99.,1e5)
        fill,rows=execute(self.day,"SOLUSDT",seq,*args)
        self.assertAlmostEqual(fill[0],125)
        self.assertLess(fill[-1],0)
        self.assertEqual(len(rows),6)
        self.assertEqual(rows[1][3],76)
        self.assertEqual(rows[-1][-1],EARLY_EXIT)
        with self.assertRaises(ValueError):
            execute(self.day,"SOLUSDT",seq[:-1],*args)
