import unittest
import numpy as np
from assets83 import calendar,random_others,ASSETS
from depth84 import imbalance,usable_before_break
from filter85 import sample,masks


class Study(unittest.TestCase):
    def test_paired_alternatives(self):
        indexes = np.arange(len(ASSETS))
        values = random_others(indexes,np.random.default_rng(42),500)
        for i,col in enumerate(values.T):
            self.assertEqual(set(col),set(indexes)-{i})

    def test_exact_slots(self):
        idx = np.array([[8,3,7],[8,9,0],[11,4,0]])
        days,p = calendar(idx,[1,2,3])
        np.testing.assert_array_equal(days,[8,11])
        np.testing.assert_array_equal(np.argwhere(p),[[0,3,1],[0,9,2],[1,4,3]])
        with self.assertRaises(ValueError):
            calendar(np.array([[0,1,1],[0,1,2]]),[3,4])

    def test_imbalance(self):
        b = dict(state="ok",bids=[(9,1)]*5+[(8,200)],asks=[(10,1)]*5)
        self.assertAlmostEqual(imbalance(b)[1],-1/19)
        b["asks"].pop()
        self.assertEqual(imbalance(b),("short",None))

    def test_ignore_unseen_break(self):
        from unittest.mock import Mock
        c = Mock()
        c.execute.return_value.fetchone.return_value = (2_000_000_000,)
        info = dict(invalid=0,reversed=0,snapshots=0,updates=3,breaks=1)
        self.assertEqual(usable_before_break(c,info,info,[1000,1999,2000,2001]),[1000,1999])
        self.assertFalse(usable_before_break(c,info,dict(info,invalid=1),[1000]))

    def test_missing_book_and_future_time(self):
        p = np.ones((1,1,1))
        row = dict(d=0,i=0,a=0,at=1790000000000,start=1789999999000,asset="BTC",decision="dummy")
        support,selected,_ = masks(p,[row],{})
        self.assertFalse(support.any() or selected.any())
        with self.assertRaises((AssertionError,ValueError,RuntimeError)):
            masks(p,[dict(row,start=row["at"])],{})

    def test_random_counts(self):
        p = np.ones((3,4,2))
        p[0,0] = 0
        x = np.zeros_like(p)
        x[0,1] = 1
        x[2] = 1
        y = sample(p,x,np.random.default_rng(42))
        np.testing.assert_array_equal(x.sum((1,2)),y.sum((1,2)))
        self.assertTrue((y<=p).all())
