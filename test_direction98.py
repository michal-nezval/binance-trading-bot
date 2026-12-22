import unittest
import numpy as np
import direction98 as d
import score98 as s


class Direction(unittest.TestCase):
    def test_strict_threshold_and_padding(self):
        x=np.full((2,d.K,d.W),d.MINIMUM)
        x[0,-1,2]+=.0001
        out=s.signal(x)
        self.assertEqual(out.shape,(2,d.o.N,d.W))
        self.assertEqual((out>0).sum(),1)
        self.assertGreater(out[0,d.K-1,2],0)
        self.assertTrue((out[:,d.K:]==0).all())

    def test_same_slot_against_basket(self):
        x=np.zeros((30,2,2))
        x[:,0,1]=.01
        target=np.broadcast_to([[.03,.01],[.03,-.01]],x.shape)
        printed=np.ones_like(x,bool)
        printed[:,0,0]=False
        result=s.describe(x,target,printed)
        self.assertEqual(result["signal"]["slots"],30)
        self.assertAlmostEqual(result["signal"]["lift_bp"],-100.)
        self.assertEqual(result["signal_all_printed"]["slots"],0)
        self.assertAlmostEqual(result["mean_daily_lift_bp"]["net"],50.)

    def test_calendar(self):
        days=[]
        for past,test in d.folds():
            self.assertEqual(past.stop+1,test.start)
            days.extend(d.a.DAYS[test])
        self.assertEqual(tuple(days),d.tape.TEST)
        self.assertEqual((d.CLOCK[0],d.CLOCK[-1],len(d.CLOCK)),(0,1350,271))

    def test_forward_endpoints(self):
        x=np.zeros((1,1440,len(d.m.COLUMNS)))
        x[:,:,3]=10.
        x[0,1,4:7]=[3,30,1]
        x[0,60,4:7]=[1,1000,1]
        x[0,61,4:7]=[3,33,1]
        x[0,1411,3]=8.
        y,p=d.returns(x)
        self.assertAlmostEqual(y[0,0],.1)
        self.assertAlmostEqual(y[0,-1],-.2)
        self.assertTrue(p[0,0])
        self.assertEqual(int(p.sum()),1)
        x[0,61,6]=0
        with self.assertRaises(ValueError):
            d.returns(x)

    def test_no_mutual_time_influence(self):
        x=np.random.default_rng(98).normal(size=(2,10,d.W,len(d.LOCAL))).astype(np.float32)
        x[0,0,:,len(d.a.PRICE):]=np.nan
        common,risk,scale=d.design(x)
        self.assertEqual(common.shape,(2,10,len(d.COMMON)))
        self.assertTrue((risk>=.003).all())
        self.assertTrue((scale>=.003).all())
        for left,right in zip(d.design(x[:1,:1]),(common,risk,scale)):
            np.testing.assert_array_equal(left,right[:1,:1])
        np.testing.assert_allclose(d.combine(scale,risk).mean(-1),scale)
