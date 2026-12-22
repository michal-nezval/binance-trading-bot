import unittest
import numpy as np
import catch129 as c
import repeat129 as rp
import score129 as s


class CatchTests(unittest.TestCase):
    def test_past_beta_without_intercept(self):
        x=np.ones((28,288,8,3))
        slope=np.array([1.,1.,.5,.75,1.,1.2,1.4,2.])
        x[...,1]=np.exp(np.arange(288)[:,None]*.0003*slope)
        x[0,0,2,2]=0
        beta,n=c.betas(x)
        np.testing.assert_allclose(beta,slope[2:],atol=1e-10)
        self.assertEqual(n[0],28*95-1)
        self.assertEqual(n[1],28*95)

    def test_leaders_and_future(self):
        x=np.ones((288,8,3))
        x[3,:,1]=[1.02,1.01,1.,1.01,1.04,1.02,1.02,1.03]
        n,signals=c.detect(x[:4],np.ones(6))
        self.assertEqual(n,1)
        self.assertEqual(signals[0][:2],(4,(2,4,2,0,1)))
        x[4:,:,1]*=1.5
        self.assertEqual(c.detect(x,np.ones(6))[1][0][:2],signals[0][:2])
        x[3,1,1]=1.
        self.assertFalse(c.detect(x[:4],np.ones(6))[1])

    def test_both_endpoints_and_gap(self):
        x=np.ones((4,8,3))
        x[3,:,1]=1.01
        self.assertEqual(c.detect(x,np.ones(6)),(1,[]))
        x[3,3,1]=.9
        x[0,4,2]=0
        self.assertEqual(c.detect(x,np.ones(6)),(0,[]))

    def test_expiry(self):
        for t in (5,55,60):
            self.assertEqual(s.hold(0,np.array([[np.log1p(t)]]))[0]>0,t==60)

    def test_repeated(self):
        rows=[dict(minute=k) for k in (20,80,85,150,155)]
        self.assertEqual(list(rp.repeated(rows)),[rows[1],rows[2],rows[4]])
        self.assertEqual(list(rp.repeated(rows[:1])),[])
