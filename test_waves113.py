import unittest
import numpy as np
import score113 as s
import labels113 as h

w=s.w


class WaveTest(unittest.TestCase):
    def test_calendar(self):
        dates=[]
        for train,cal,test in w.folds():
            self.assertEqual(train.stop+1,cal.start)
            self.assertEqual(cal.stop+1,test.start)
            self.assertEqual(cal.stop-cal.start,60)
            dates.extend(s.a.DAYS[test])
        self.assertEqual(tuple(dates),tuple(s.DAYS))

    def test_horizon_and_fill(self):
        n=len(s.o.I)
        net=np.full((3,n),np.nan)
        finish=np.full((3,n),s.o.MISSING)
        self.assertEqual(s.o.SCENARIOS[0],"normal")
        mask=s.o.J-s.o.I==47
        net[0,mask]=np.arange(235)
        finish[0,mask]=1200
        j=np.flatnonzero(mask)[1]
        finish[0,j]=s.o.MISSING
        net[0,j]=np.nan
        net[0,-1]=99.
        result=h.extract(dict(net=net,finish=finish))
        self.assertEqual(result[0],0)
        self.assertEqual(result[1],0)
        self.assertEqual(result[-1],234)
        self.assertEqual((h.K-1)*5+240,1410)
        net[0,j]=0.
        with self.assertRaises(ValueError):
            h.extract(dict(net=net,finish=finish))

    def test_partition(self):
        threshold=1.25
        self.assertEqual(h.LIMIT,threshold)
        y=np.array([-2,-threshold,0,threshold,3])
        masks=np.array(w.groups(y))
        np.testing.assert_array_equal(masks.sum(0),np.ones(5))
        np.testing.assert_array_equal(masks.argmax(0),[0,0,1,2,2])
        self.assertAlmostEqual(w.expected(.6,.25,[-2.,-.1,3.]),-.49)

    def test_context_pair(self):
        a,b=map(w.columns,w.ARMS)
        self.assertEqual(len(a),112)
        self.assertEqual([w.d.LOCAL[i] for i in a if i not in b],list(s.a.panel.s.TREND))

    def test_entry_clock(self):
        x=np.tile([.7,.3,.2,.1,.4],(235,8,1))
        score,win,base=s.instructions(x)
        self.assertEqual(score.shape,(282,8))
        self.assertTrue((score[:235]==.4).all())
        self.assertFalse(score[235:].any())
        self.assertAlmostEqual(win[0,0],.21)
        self.assertAlmostEqual(base[0,0],.02)

    def test_weighted_blocks(self):
        n=np.arange(100)
        ci=s.gain_interval(-.25*n,n)
        self.assertEqual(set(ci.values()),{-.25})
