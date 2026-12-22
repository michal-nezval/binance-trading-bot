import unittest
import numpy as np
import breadth132 as b
from score132 import attribute


class BreadthTests(unittest.TestCase):
    def test_loose_first_then_broad(self):
        x=np.ones((1440,8,8))
        x[19,:4,3]=[.965,.99,.99,.99]
        x[24,1:5,3]=[.97,.98,.98,.98]
        y=b.pick(x)
        self.assertEqual(y["loose3"][:2],(20,b.m.ASSETS[0]))
        self.assertEqual(y["loose2"][:2],y["loose3"][:2])
        self.assertEqual(y["broad2"][:2],(25,b.m.ASSETS[1]))
        self.assertNotIn("broad3",y)

    def test_inactive_and_boundary(self):
        x=np.ones((1440,8,8))
        x[1334,:4,3]=.97
        x[1339,:4,3]=.7
        self.assertEqual(b.pick(x)["broad3"][0],1335)
        x[1315:1320,0,5]=0
        self.assertFalse(b.pick(x))
        x[1315:1320,0,5]=1
        x[1330:1335,3,5]=0
        self.assertFalse(b.pick(x))

    def test_differences(self):
        vals={("a","loose"):(20,-2.),("a","strict"):(25,1.),
              ("b","loose"):(30,-5.),("c","loose"):(25,7.),("c","strict"):(25,7.)}
        out=attribute("abcd",vals,"strict","loose")
        self.assertEqual([out[k]["delta"] for k in ("same","later","skipped")],[0.,3.,5.])
        vals["a","strict"]=(15,1.)
        with self.assertRaises(ValueError):
            attribute("abcd",vals,"strict","loose")

    def test_no_retry(self):
        x=np.ones((1440,8,8))
        x[19,:4,3]=.98
        early=b.pick(x)["broad2"]
        x[24,:4,3]=.96
        self.assertEqual(early,b.pick(x)["broad2"])
        self.assertEqual(b.pick(x)["broad3"][0],25)
