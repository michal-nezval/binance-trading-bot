import unittest
import numpy as np
from exit38 import DAY, STEP, PLAN, exit_labels, slope, filter_buys
from periodic27 import decide, BUFFER, STOP, edge, stamp


class Gate(unittest.TestCase):
    def test_exit_labels_match_policy_when_fills_missing(self):
        rng = np.random.default_rng(38)
        n = 384
        start = stamp("2025-01-01")
        t = start-20*DAY+np.arange(n,dtype=np.int64)*STEP
        p = rng.normal(36,18,(n,8))
        m = 100+rng.normal(0,2,(n,8))
        f = np.tile([100.,1e5,1e5],(n,8,2,1))
        f[:,:,0,0]=m+rng.normal(0,.1,(n,8))
        f[::7,:,0,2]=0
        f[::11,:,0,1]=0
        dates,predicted,observed,end = exit_labels(t,p,m,f,start)
        expected = []
        for i in range(n):
            action,a,_ = decide(p[i],None)
            if action!="buy" or f[i,a,0,1]==0 or f[i,a,0,2]==0:
                continue
            px = f[i,a,0,0]
            close = None
            for j in range(i+1,n):
                if decide(p[j],a,m[j,a]<=px*(1-STOP))[0]=="sell" and f[j,a,0,2]>0:
                    close = j
                    break
            expected.append([t[i],p[i,a],10000*(f[close,a,0,0]/px-1) if close else np.nan,
                             t[close]+120000 if close else 0])
        np.testing.assert_allclose(np.column_stack((dates,predicted,observed,end)),expected)
        with self.assertRaises(ValueError):
            exit_labels(t,p,m,f,t[-1]+120000)

    def test_one_vote_per_day_and_unresolved(self):
        n = PLAN["min_days"]
        when = np.arange(n,dtype=np.int64)*DAY
        x,y = np.ones(n),np.arange(n)%2
        self.assertAlmostEqual(slope(when,x,y),.5)
        self.assertAlmostEqual(slope(np.r_[when,0],np.r_[x,1],np.r_[y,0]),.5)
        self.assertEqual(slope(when[:-1],x[:-1],y[:-1]),0.)
        self.assertEqual(slope(when,x,np.where(when==0,np.nan,y)),0.)
        self.assertEqual(slope(when,x,y*4),1.)

    def test_gate_never_blocks_an_exit_or_changes_market(self):
        t = np.arange(3,dtype=np.int64)*STEP
        p = np.full((3,8),edge()*2)
        f = np.tile([100.,1e5,1e5],(3,8,2,1))
        gated,keep = filter_buys(t,p,f,{0:.5,STEP:1.,2*STEP:0.},BUFFER)
        self.assertEqual(keep.tolist(),[False,True,False])
        np.testing.assert_array_equal(gated[:,:,:,::2],f[:,:,:,::2])
        self.assertTrue(np.all(gated[~keep,:,:,1]==0))
        self.assertTrue(np.all(f[:,:,:,1]==1e5))
