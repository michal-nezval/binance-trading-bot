import unittest
from unittest.mock import patch
import numpy as np

from lag25 import ASSETS,detect,response,simulate,RULES,CAPITAL,ROLES
from lag25_review import audit,paired,FIELDS
from market import stamp
from spot_archive import DAY


class LagTest(unittest.TestCase):
    def setUp(self):
        self.bars=np.full((len(ASSETS),1440,8),100.)
        self.bars[:,:,5]=20000
        self.bars[:,:,7]=10000

    def impulse(self,d=30,sign=1):
        self.bars[:,d-1,3]+=sign*np.array([.3,.1,.4,.4,.1,-.2,.25,.23])
        self.bars[0,d-1,7]+=sign*1000

    def test_prefix_and_ties(self):
        self.impulse()
        prefix=list(detect(self.bars[:,:30]))
        self.assertEqual(prefix[0][:3],(30,"up",(1,2,0)))
        self.assertEqual(prefix,list(detect(self.bars)))
        self.assertFalse(list(detect(self.bars[:,:29])))
        self.bars[1,31,5]=0
        self.assertEqual(prefix,list(detect(self.bars)))
        self.assertIsNone(response(self.bars[1],30))

    def test_negative_sign_and_skip(self):
        for d in (30,128,130,230,330,1351):
            self.impulse(d,-1)
        self.assertEqual([x[:3] for x in detect(self.bars)],
                         [(d,"down",(1,2,0)) for d in (30,130,230)])

    def test_gate(self):
        self.impulse(1351)
        self.assertFalse(list(detect(self.bars)))
        self.impulse()
        self.bars[0,29,7]=10999
        self.assertFalse(list(detect(self.bars)))
        self.bars[0,29,7]=11000
        self.bars[5,28,5]=0
        self.assertFalse(list(detect(self.bars)))
        self.bars[5,28,5]=1
        self.bars[2:4,29,3]=100.28
        self.assertFalse(list(detect(self.bars)))

    def test_wait_excluded_from_entry(self):
        self.impulse()
        self.bars[1,31:,0:4]=102
        self.bars[1,36,0]=103
        move,wait,one,five,*_=response(self.bars[1],30)
        self.assertAlmostEqual(wait,102/100.1-1)
        self.assertAlmostEqual(five,103/102-1)
        self.assertEqual(one,0)
        orders,_,_=simulate(self.bars,[(29,1)],RULES[0],CAPITAL,0)
        self.assertEqual(orders[0][1:5],[30,31,91,92])
        self.assertAlmostEqual(orders[0][-3],0)
        self.assertLess(orders[0][-2],0)

    def test_weekly_pairing(self):
        def group(diff):
            return {role:{k:diff if role=="slow" else 0 for k in FIELDS} for role in ROLES}
        sample=[(("2025-01-01",30),group(.01)),(("2025-01-02",30),group(.01)),
                (("2025-01-08",30),group(.04))]
        stats=paired(sample)
        self.assertEqual(stats["weeks"],2)
        self.assertAlmostEqual(stats["diff"][1],2)
        self.assertEqual((stats["lo"][1],stats["hi"][1]),(1,4))

    def test_reconcile(self):
        self.impulse()
        day="2025-02-01"
        calendar=[dict(date=day,used=1,signals=1)]
        d,side,assets,btc,share=next(detect(self.bars))
        events=[dict(date=day,d=d,side=side,role=role,asset=ASSETS[a],btc=btc,buy_share=share,
                     complete="1",**dict(zip(FIELDS,response(self.bars[a],d)))) for role,a in zip(ROLES,assets)]
        orders,_,_=simulate(self.bars,[(d-1,assets[0])],RULES[0],CAPITAL,0)
        order=dict(date=day,side=side,mode="normal",role="slow",
                   **dict(zip("asset d entry decision exit reason cost proceeds gross pnl participation".split(),orders[0])))
        with patch("lag25_review.FIRST",stamp(day)),patch("lag25_review.LAST",stamp(day)+DAY):
            audit(calendar,events,[order])
            with self.assertRaises(ValueError):
                audit(calendar,events[:-1],[order])
            with self.assertRaises(ValueError):
                audit(calendar,events,[order,order])
            with self.assertRaises(ValueError):
                audit(calendar,events,[dict(order,pnl=10.)])
