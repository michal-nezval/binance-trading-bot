import unittest
import numpy as np
import hazard133 as h
import score133 as s


class HazardTests(unittest.TestCase):
    def test_strict_future(self):
        for later,y in ((None,0),(25,1),(80,1),(85,0)):
            self.assertEqual(h.label(20,later),y)
        for t in (15,20,1340):
            with self.assertRaises(ValueError):
                h.label(20,t)

    def test_decision(self):
        self.assertEqual(s.choose((20,0),(20,0),None,.1),(20,0))
        self.assertEqual(s.choose((20,0),(150,1),.3,.1),(150,1))
        self.assertEqual(s.choose((20,0),(150,1),.1,.1),(20,0))
        self.assertIsNone(s.choose((20,0),None,.2,.1))

    def test_prefix(self):
        x=np.ones((1440,8,8))
        x[19,:4,3]=.98
        self.assertEqual(h.opportunity(x),((20,0),None))
        z=h.features(x[:20])
        x[79,:4,3]=.96
        self.assertEqual(h.opportunity(x),((20,0),(80,0)))
        self.assertEqual(z,h.features(x[:20]))
        self.assertAlmostEqual(z[0],.02)

    def test_auc(self):
        y=np.array([0,1,1,0])
        values=s.metrics(y,np.array([.1,.5,.9,.5]),.6)
        self.assertEqual(values["auc"],.875)
        self.assertEqual(values["precision"],1)
        self.assertEqual(values["recall"],.5)
        self.assertEqual(s.metrics(y,np.ones(4)*.5,.5)["auc"],.5)

    def test_dates(self):
        self.assertEqual(h.TRAIN[-1],"2024-03-30")
        self.assertEqual(h.DAYS[0],"2024-04-01")
        with self.assertRaises(ValueError):
            h.fit([(h.DAYS[0],)])
