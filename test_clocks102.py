import unittest
import numpy as np
import clocks102 as c
import replay102 as r
from sensitivity102 import Entry
from test_fills93 import market


class Clocks(unittest.TestCase):
    def test_fill_schedule(self):
        side=market((1,100,100,0),(1,50,200,0),(2,40,100,0)).buy
        side.times[1]+=10_000_000
        after=Entry(side,"after10s").take(1,2,100.,.01)
        average=Entry(side,"distributed").take(1,2,100.,.01)
        raw=Entry(side,"original").take(1,2,100.,.01)
        self.assertAlmostEqual(after.got,2.)
        self.assertAlmostEqual(average.got,1.5)
        self.assertAlmostEqual(raw.got,1.)
        self.assertEqual(side.boundaries[1],0)
        self.assertEqual(after.first_us,70_000_000)

    def test_exit_grid_tracks_entry_not_wall_clock(self):
        x=np.ones(1440)*100
        x[19],x[34],x[49]=102.,101.,100.
        self.assertTrue(r.exit_at(x,10,45))
        self.assertFalse(r.exit_at(x,10,30))
        self.assertFalse(r.exit_at(x,10,50))
        x[50:]=1.
        self.assertTrue(r.exit_at(x,10,45))
        x[34]=100.
        self.assertFalse(r.exit_at(x,10,45))

    def test_grid_scores(self):
        x=np.zeros((1,c.LIMIT+1,len(c.m.ASSETS)))
        x[0,:4,1]=[31,30,30.0001,35]
        x[0,-1,2]=33
        out=c.proposals(x)
        np.testing.assert_array_equal(sum(out[k] for k in c.ARMS[1:]),out["five"])
        self.assertEqual((out["quarter"]>0).sum(),3)
        self.assertFalse(out["offset5"].any())
        self.assertEqual((out["offset10"]>0).sum(),1)
        self.assertTrue((out["five"][:,280:]==0).all())

    def test_shifted_features_use_known_bars(self):
        panel=np.ones((8,2880,8))
        panel[:,:,:4]=100
        panel[:,:,7]=.5
        for offset in range(3):
            slot=12
            data=panel.copy()
            minute=slot*15+offset*5
            data[:,1440+minute:,:4]=200
            inputs=c.inputs(data,offset)
            self.assertAlmostEqual(inputs[slot,0,-2],1-minute/1440,places=6)
            self.assertAlmostEqual(inputs[slot,0,0],0.)
            self.assertGreater(inputs[slot+1,0,1],.5)
            if offset==0:
                bars,_=c.obs.aggregate(data[:,:(96+slot)*15])
                expected=c.obs.features(bars)
                np.testing.assert_array_equal(inputs[:slot+1],expected[0])

    def test_calendar(self):
        self.assertEqual(c.quarter("2026-03-31"),"2026-01")
        self.assertEqual(c.quarter("2026-04-01"),"2026-04")
        self.assertEqual(c.quarter("2026-12-19"),"2026-10")
