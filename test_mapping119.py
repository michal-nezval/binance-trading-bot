import unittest
import numpy as np
import mapping119 as m
import history119 as h


class MappingTests(unittest.TestCase):
    def test_inverse(self):
        scale=m.a.Calibration(.25,1.2,.35,500)
        self.assertAlmostEqual(scale.apply(m.needed(scale)),.60)
        self.assertIsNone(m.needed(m.a.Calibration(0.,0.,.59,100)))
        self.assertEqual(m.needed(m.a.Calibration(0.,0.,.60,100)),0.)

    def test_delete_whole_days(self):
        keep=np.stack(list(m.blocks(60)))
        self.assertEqual(keep.shape,(6,60))
        np.testing.assert_array_equal(keep.sum(0),np.full(60,5))
        for i,row in enumerate(keep):
            np.testing.assert_array_equal(np.flatnonzero(~row),np.arange(i*10,i*10+10))
        with self.assertRaises(ValueError):
            list(m.blocks(59))

    def test_score_coverage(self):
        p=np.zeros((4,3,8))
        p[0,0,:4]=.6
        p[1,2,:3]=.9
        p[2,0,:6]=.75
        p[2,1,:5]=.7
        r=m.support(p)
        self.assertEqual((r["observations"],r["clocks"],r["days"]),(18,3,2))
        self.assertEqual(r["fourth_max"],.75)

    def test_features_use_closed_minutes(self):
        raw=np.ones((1440,8,8))
        raw[:,:,7]=.5
        prev=raw.copy()
        expected=h.features(prev,raw)
        raw[300:,:,:4]=1.01
        changed=h.features(prev,raw)
        np.testing.assert_array_equal(changed[:61],expected[:61])
        self.assertFalse(np.array_equal(changed[61],expected[61]))
        self.assertEqual(expected.shape,(235,8,32))

    def test_archive_dates(self):
        self.assertEqual(len(h.DAYS),993)
        self.assertEqual(h.DAYS[-len(m.a.DAYS):],m.a.DAYS)
        self.assertEqual(h.DAYS[1],"2024-04-02")

    def test_archive_reconciliation(self):
        x=np.ones((2,1440,8))
        y=x.copy()
        y[0,2,7]+=1e-14
        np.testing.assert_array_equal(h.reconcile(x,y),y)
        for column,amount in ((3,1e-13),(6,1.),(5,.01)):
            changed=y.copy()
            changed[0,2,column]+=amount
            with self.assertRaises(AssertionError):
                h.reconcile(x,changed)
