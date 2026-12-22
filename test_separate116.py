import unittest
import numpy as np
import score116 as s
import separate116 as u
import reliability116 as reliability


class SeparateTests(unittest.TestCase):
    def test_calendar(self):
        dates=[]
        for train,cal,test in u.folds():
            self.assertEqual(cal.start,train.stop+1)
            self.assertEqual(cal.stop-cal.start,60)
            self.assertEqual(test.start,cal.stop+1)
            dates.extend(u.a.DAYS[test])
        self.assertEqual(tuple(dates),u.CALENDAR)
        self.assertEqual(len(u.NAMES),107)
        self.assertEqual((len(u.EARLY),len(u.DAYS)),(151,263))

    def test_weights(self):
        fractions=np.array([0.,.25,.75,.5])
        weights=u.weights(fractions)
        self.assertEqual(weights[0],0.)
        self.assertAlmostEqual(weights.mean(),1.)
        self.assertEqual(weights[2]/weights[1],3.)
        for invalid in ([0.,0.],[-1.,1.],[2.,1.]):
            with self.assertRaises(ValueError):
                u.weights(np.array(invalid))

    def test_choice(self):
        x=np.array([[.01,.01,.1,.2,.3,.2],[.008,.005,.8,.2,.3,.2],[.007,.006,1.,.2,.3,.2]])
        z=s.rank(x)
        self.assertEqual([int(z[k].argmax()) for k in ("price","product","weighted")],[0,1,2])
        x[:,3:]=.99
        for key,value in s.rank(x).items():
            np.testing.assert_array_equal(z[key],value)

    def test_break_even(self):
        z=s.rank(np.array([[u.BARRIER,u.BARRIER,1.,0.,0.,0.],
                           [.03,.03,0.,0.,0.,0.]]))
        for key,value in z.items():
            self.assertAlmostEqual(value[0],0.)
            if key!="price":
                self.assertEqual(value[1],0.)
        self.assertGreater(z["price"][1],0.)

    def test_capacity_boundary(self):
        x=np.zeros((1,1440))
        x[0,0]=1e6
        x[0,1]=100.
        x[0,2]=1e6
        x[0,11]=1e6
        cap=u.liquidity93.capacity(x,"normal")[0]
        self.assertAlmostEqual(cap[0],100*u.o.f.rates("normal")[1]*u.BUY)
        self.assertEqual(cap[1],0.)
        self.assertEqual(cap[2],s.TICKET)

    def test_equal_day_reliability(self):
        x=np.array([[[.6,.6,.6]],[[.65,0.,1.]]])
        truth=np.array([[[1,1,1]],[[0,0,1]]],bool)
        rows=reliability.bands(x,truth,["a","b"])
        self.assertEqual(sum(r[2] for r in rows),6)
        band=next(row for row in rows if row[0]==.6)
        self.assertEqual(band[2:6],(4,2,"a",3))
        self.assertEqual(band[7],.75)
        self.assertEqual(band[9],.5)
