import unittest
import numpy as np
import recovery131 as z
import score131 as s


class RecoveryTests(unittest.TestCase):
    def test_calendar(self):
        self.assertEqual(z.TRAIN[-1],"2025-06-27")
        self.assertEqual(z.TEST[0],"2025-06-29")
        self.assertEqual(len(z.TEST),539)

    def test_clock_and_prefix(self):
        x=np.ones((1440,8,8))
        x[19,:4,3]=[.97,.94,.98,.98]
        x[19,:4,2]=.93
        self.assertEqual(next(z.events(x,.01)),(20,1))
        scale,f=z.features(x[:20],1)
        self.assertAlmostEqual(scale,.06)
        x[20:]*=50
        self.assertEqual(next(z.events(x,.01)),(20,1))
        np.testing.assert_array_equal(f,z.features(x[:20],1)[1])
        x[:5,2,5]=0
        self.assertNotIn((20,1),list(z.events(x,.01)))

    def test_drop_multiplier_not_clipped(self):
        x=np.zeros((3,0))
        b=z.solve(x,np.array([.1,.2,.3]),np.array([1.,2.,1.]))
        scale=np.array([.01,.04,.5])
        np.testing.assert_allclose(z.predict(b,x)*scale,[.002,.008,.1])

    def test_win_and_cash_rules(self):
        x=np.ones((4,2))
        b=z.solve(x,np.array([0.,0.,0.,1.]),np.ones(4),True)
        np.testing.assert_allclose(z.predict(b,x),.25)
        self.assertFalse(s.selected(dict(shape="0",p_shape=".95"),"shape"))
        self.assertTrue(s.selected(dict(shape=".001",p_shape=".40"),"shape"))

    def test_training_boundary(self):
        with self.assertRaises(ValueError):
            z.fit([(z.TEST[0],)])


if __name__=="__main__":
    unittest.main()
