import unittest
import numpy as np
from sequence67 import MIN,consume,execute,stamp,rates
from depth66 import price,key
from tails68 import labels,training
from weights69 import weights


def stream(times,qty,quote):
    return tuple(np.asarray(x,dtype=float) for x in (times,qty,quote))


class SequenceTests(unittest.TestCase):
    def test_partial_final_and_tied_prints(self):
        x = stream([MIN-1,MIN,MIN,MIN*2],[9,1,1,9],[9,10,20,9])
        self.assertEqual(consume(x,1,2,20,1,True),(20,1.5,MIN,MIN))
        self.assertEqual(consume(x,1,2,1.5,1,False),(1.5,20,MIN,MIN))
        self.assertEqual(consume(x,1,2,100,1,True),(30,2,MIN,MIN))
        self.assertIsNone(consume(x,3,4,10,1,True))

    def test_split_chunk(self):
        x = stream(np.arange(300),np.ones(300),np.full(300,2))
        self.assertEqual(consume(x,0,1,256.5,.5,True),(256.5,128.25,0,256))

    def test_trade_sides_and_costs(self):
        close = np.full(1440,100.)
        close[[14,29]] = [102.,101.]
        buys = stream([MIN+50,2*MIN],[100,100],[10000,5000])
        sells = stream([45*MIN,46*MIN+5,47*MIN],[200,50,100],[50000,5000,11000])
        r = execute((buys,sells),close,0,125,"normal")
        _,_,buy,sell = rates("normal")
        self.assertEqual(r[:3],(1,47,"decline"))
        self.assertAlmostEqual(r[7],105*sell-100*buy)
        self.assertEqual(r[9],[.00005,.00005,.000005,60.])
        empty = stream([],[],[])
        r = execute((buys,empty),close,0,125,"normal")
        self.assertEqual((r[1],r[5],r[7]),(1439,1.,-r[3]))
        self.assertIsNone(execute((empty,sells),close,0,125,"normal"))

    def test_supplement_never_counts_as_snapshot(self):
        day = stamp("2026-02-06")
        r = dict(asset="SOL",start=day,end=day+3600000)
        b = dict(state="ok",bids=[(99,2)],asks=[(101,2)],spread=200.,age=40,mid=100.)
        cache = {(key(r,k),r[k]):("updates",b) for k in ("start","end")}
        self.assertEqual(key(r,"end"),("2026-02-06",1,"SOL","orderbook"))
        self.assertEqual(price(r,cache,0,125,False)[0],"no_snapshot")
        self.assertLess(price(r,cache,0,125,True)[1]["net"],0)
        self.assertEqual(price(r,cache,0,300,True)[0],"partial_buy")
        cache[key(r,"end"),r["end"]] = ("updates",dict(state="unsupported"))
        self.assertEqual(price(r,cache,0,125,True)[0],"end_unsupported")


class WinnerTests(unittest.TestCase):
    def test_symmetric_boundaries_and_residual(self):
        y = np.array([-300.,-299.,0.,299.,300.,450.])
        np.testing.assert_array_equal(labels(y,y==450,300),[0,1,1,1,2,0])
        with self.assertRaises(ValueError):
            labels(y,y==0,np.nan)

    def test_future_cannot_move_cut(self):
        y = np.arange(-50.,150.).reshape(2,100,1)
        residual = np.zeros_like(y,dtype=bool)
        before = training(y,residual,1)
        y[1] = 1000000.
        residual[1] = True
        for a,b in zip(before,training(y,residual,1)):
            np.testing.assert_array_equal(a,b)

    def test_repeated_outcomes_have_same_total_mass(self):
        c = np.array([[[2,0],[2,1],[2,0]],[[1,2],[0,1],[1,1]]])
        w = weights(c)
        self.assertEqual(w[0,:,0].sum(),w[1,0,1])
        self.assertEqual(w[0,:,1].sum()-1,w[1,1,0])
        np.testing.assert_array_equal(w[c==1],1.)
        for k in range(3):
            self.assertAlmostEqual(w[c==k].sum(),(c==k).sum())
