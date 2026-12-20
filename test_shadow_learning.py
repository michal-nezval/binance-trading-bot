import unittest
import numpy as np

from shadow_learning import Online,DAY,START,pick,walk
from shadow_audit import batch


class ShadowLearningTests(unittest.TestCase):
    def test_batch_and_online_match_with_irregular_observations(self):
        x=np.array([[1.,2.],[3.,5.],[-2.,4.]])
        y=np.array([.002,.013,-.009])
        dates=np.array([0,0,180*DAY])
        model=Online(2)
        model.close(0,x[:2],y[:2])
        model.close(180*DAY,x[2:],y[2:])
        a,w=batch(dates,x,y,181*DAY)
        np.testing.assert_allclose(model.weights(181*DAY),np.r_[a,w])
        with self.assertRaises(ValueError):
            model.weights(180*DAY)
        with self.assertRaises(ValueError):
            model.close(180*DAY,x,y)

    def test_first_positive_does_not_read_later_signals(self):
        def future():
            yield -.0001
            yield .0002
            raise AssertionError("Future prices read")
        self.assertEqual(pick(future()),1)
        self.assertIsNone(pick([0.,-.001]))

    def test_reveal_after_close_and_skip_unavailable(self):
        dates=[START+i*DAY for i in range(-170,2)]
        rows=[(d,[("SOLUSDT",np.zeros(9)) for _ in range(6)]) for d in dates]
        data={("normal",d,i):("SOLUSDT",125.,1.) for d in dates for i in range(6)}
        first=list(walk(rows,data))
        data["normal",START,3]=("SOLUSDT",0.,0.)
        data["normal",START,4]=("SOLUSDT",125.,-10.)
        second=list(walk(rows,data))
        for rule in first[0][3]:
            np.testing.assert_equal(first[0][3][rule],second[0][3][rule])
        history=second[1][4]
        self.assertEqual(history["own"][1],1021)
        self.assertEqual(history["all"][1],1025)
        self.assertEqual(history["cross_frozen"][1],1020)
        np.testing.assert_equal(first[1][3]["own"],second[1][3]["own"])
        self.assertFalse(np.allclose(first[1][3]["all"],second[1][3]["all"]))
