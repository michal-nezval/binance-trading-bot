import unittest
import numpy as np
import audit156 as a
from audit156 import s,t


class Early(unittest.TestCase):
    def test_tail(self):
        raw=np.ones((1440,8))
        raw[:,7]=0
        self.assertEqual(t.cutoff(raw,20),1440)
        raw[:,5]=101001
        self.assertEqual(t.cutoff(raw,20),84)
        raw[23,2]=.5
        self.assertEqual(t.cutoff(raw,20),85)

    def test_direction(self):
        raw=np.ones((1440,8))
        raw[83,5]=110001
        data=np.array([[1,1,1,21*t.MIN,0],[1,1,1,23*t.MIN,0],[1,110000,110000,83*t.MIN,1]])
        a.check_window(data,raw[:,3],raw,20,84)
        with self.assertRaises(ValueError):
            a.check_window(data[1:],raw[:,3],raw,20,84)
        with self.assertRaises(ValueError):
            a.check_window(data,raw[:,3],raw,20,83)

    def test_gaps(self):
        d="2021-04-23"
        days={d:dict(signal=None)}
        stats=dict(submitted=0,omitted=[],halt="",net=0,filled=0,winners=0)
        self.assertEqual(a.check_paths(days,stats,[],{d:0}),0)
        with self.assertRaises(ValueError):
            a.check_paths(days,stats,[],{d:1})
        with self.assertRaises(ValueError):
            a.check_paths(days,dict(stats,submitted=1),[dict(day=d)],{d:0})

    def test_requirements(self):
        groups={sc:{"125":{kind:dict(net=1,active_days=30,halt="",residual=0)
                           for kind in ("full","ex3")}} for sc in s.COSTS}
        self.assertFalse(s.failures(groups,{"low":.001}))
        groups["normal"]["125"]["ex3"]["net"]=0
        groups["thin"]["125"]["full"]["active_days"]=29
        self.assertEqual(s.failures(groups,{"low":0}),["normal/ex3","thin/sample","confidence"])
