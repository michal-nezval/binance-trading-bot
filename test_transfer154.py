from types import SimpleNamespace
import unittest
import numpy as np
from unittest.mock import patch
import basket154 as b


def leg(first,*values):
    return SimpleNamespace(first=first,last=first+len(values)-1,marks=np.array(values),net=values[-1],
                           trigger=first+1,left=0.,paid=50.)


class Transfer(unittest.TestCase):
    def test_account_marks_keep_closed_leg(self):
        end,marks=b.combined([leg(21,0.,20.),leg(21,1.,2.,3.,4.)])
        np.testing.assert_array_equal(marks,[1.,22.,23.,24.])
        self.assertEqual(end,24)

    def test_overlapping_marks_not_individual_drawdowns(self):
        _,v=b.combined([leg(21,-8.,1.,0.),leg(21,7.,-4.,2.)])
        np.testing.assert_array_equal(v,[-1.,-3.,2.])

    @patch.object(b,"TEST",("d",))
    def test_lock_until_last_and_no_redistribution(self):
        assets=list("ABCDEFGH")
        def fill(d,t,k,cap,sc):
            self.assertEqual(cap,62.5)
            if k=="A":
                return leg(t+1,0.,2.)
            if k=="B":
                return leg(t+1,0.,0.,0.,0.,1.)
        clocks={"d":{b.MAIN:[20,25,30]}}
        acct,n=b.replay(b.MAIN,assets,"normal",clocks,fill)
        self.assertEqual((n,len(acct.orders),acct.cash),(2,16,10006.))
        self.assertEqual([x[1] for x in acct.ledger],[20,20,30,30])

    @patch.object(b,"TEST",("d",))
    def test_halt_when_any_leg_has_residual(self):
        def fill(d,t,k,cap,sc):
            tx=leg(t+1,-1.,-.5)
            tx.left=int(k=="B")
            return tx
        acct,n=b.replay(b.MAIN,list("AB"),"normal",{"d":{b.MAIN:[20,80]}},fill)
        self.assertEqual((n,acct.halt),(1,"inventory d"))

    @patch.object(b,"TEST",("d",))
    def test_all_missed(self):
        acc,n=b.replay("A",["A","B"],"normal",{"d":{b.MAIN:[20,25]}},lambda *args:None)
        self.assertEqual((len(acc.orders),acc.cash,n),(2,10000.,0))
