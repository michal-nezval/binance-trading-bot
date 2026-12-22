import unittest
import numpy as np
from test_fills93 import market
from depth135 import sweep
import execution135 as e


class CapacityTests(unittest.TestCase):
    key=("2025-01-17",20,"BTC")

    def test_partial_and_combined(self):
        book=market((23,100,500,0),(33,110,200,1),(40,110,500,1))
        tx=e.checked(book,500,e.RULES["combined_stress"],"ten",self.key,{},None)
        self.assertAlmostEqual(tx.qty,2.5)
        self.assertEqual((tx.trigger,tx.sale,tx.last),(30,33,40))
        self.assertAlmostEqual(tx.gross,25.)

    def test_risk_first(self):
        book=market((21,100,500,0),(26,96,500,1),risk=24)
        tx=e.checked(book,500,e.RULES["normal"],"learned",self.key,{},None)
        self.assertEqual((tx.reason,tx.trigger),("risk",25))
        with self.assertRaises(ValueError):
            e.checked(book,2001,e.RULES["normal"],"learned",self.key,{},None)

    def test_actual_fill_changes_decision(self):
        book=market((21,99,200,0),(21,102,1000,0),(26,105,500,1),(31,105,500,1))
        features=np.ones(len(e.l.NAMES))
        x={(*self.key,t):features for t in (5,10)}
        n=len(features)+1
        model={}
        for age in ("5","10"):
            v=dict(mean=[0.]*n,sd=[1.]*n,coef=[float(age=="10")]+[0.]*(n-1)+[1.],binary=False)
            model[age]=dict(delta=v,win=dict(v,binary=True),prob=.5)
        def run(size):
            return e.checked(book,size,e.RULES["normal"],"learned",self.key,x,model)
        self.assertEqual(run(125).trigger,25)
        self.assertEqual(run(500).trigger,30)

    def test_sweep(self):
        data=np.array([[101+i,1,100-i,2] for i in range(5)],float).ravel()
        self.assertIsNone(sweep(np.full(20,np.nan),125,True))
        self.assertTrue(sweep(data,203,True)["full"])
        self.assertAlmostEqual(sweep(data,203,True)["price"],101.5)
        self.assertFalse(sweep(data,11,False)["full"])
        self.assertAlmostEqual(sweep(data,3,False)["quote"],299.)
