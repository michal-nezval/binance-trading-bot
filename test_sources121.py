import unittest
import numpy as np
import audit121 as q
import minute121 as v
import score121 as r
from score121 import f


class SourcesTests(unittest.TestCase):
    def test_partition(self):
        self.assertEqual(list(map(len,f.SCHEMA.values())),[32,56,62,83,86,107])
        self.assertEqual(set(f.SCHEMA[r.T])-set(f.MINUTE),set(f.TICK))
        self.assertEqual(set(f.SCHEMA[r.B])-set(f.MINUTE),set(f.BOOK))
        self.assertFalse(set(f.TICK)&set(f.BOOK))
        self.assertEqual(set(f.MINUTE)|set(f.TICK)|set(f.BOOK),set(f.NAMES))
        for arm in f.SCHEMA:
            self.assertEqual([f.d.LOCAL[i] for i in f.ids(arm)],list(f.SCHEMA[arm]))

    def test_temporal_features(self):
        old=np.ones((1440,8,8))
        x=old.copy()
        old[...,7]=.5
        x[...,7]=.5
        expected=v.extra(old,x)
        x[100:,0,7]=1.
        changed=v.extra(old,x)
        np.testing.assert_array_equal(changed[:21],expected[:21])
        self.assertEqual(changed[21,0,v.FIELDS.index("pressure_5m")],1.)
        self.assertEqual(changed[21,0,v.FIELDS.index("relative_pressure")],1.)
        x[105,:,4:]=0.
        self.assertTrue(np.isfinite(v.extra(old,x)).all())

    def test_factorial(self):
        scores={r.M:1.,r.T:3.,r.B:5.,r.F:9.,r.SHORT:0.,'book56':1.}
        values=r.effects(scores)
        self.assertEqual(values['trades'],3.)
        self.assertEqual(values['book'],5.)
        self.assertEqual(values['interaction'],2.)
        self.assertEqual(values['book_no_trades'],4.)
        self.assertEqual(values['book_with_trades'],6.)

    def test_concentration(self):
        result=q.concentration(np.array([1.,0.,-.5,3.,4.]),list("abcde"))
        self.assertEqual(result["largest_day"],"e")
        self.assertEqual(result["changed"],4)
        self.assertEqual(result["without_three"],-.5)
