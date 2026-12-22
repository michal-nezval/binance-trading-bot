import unittest
import numpy as np
import signals143 as s
import score143 as z
from signals143 import f,m


class Hourly(unittest.TestCase):
    def setUp(self):
        self.raw=np.full((1440,8,8),100.)
        self.raw[64,:4,3]=97.
        self.raw[64,2,3]=95.

    def test_endpoint_and_rank(self):
        self.assertIsNone(s.select(self.raw[:64],60))
        self.assertEqual(s.select(self.raw[:65],60),(65,m.ASSETS[2]))
        self.raw[64,1,3]=95.
        self.assertEqual(s.select(self.raw,60),(65,m.ASSETS[1]))
        self.raw[:5,0,5]=0
        self.assertIsNone(s.select(self.raw,60))

    def test_slow_only_and_features(self):
        self.raw[49,:4,3]=97.
        self.raw[49,2,3]=95.
        self.assertEqual(f.first(self.raw,3,60),(65,2))
        self.assertAlmostEqual(f.features(self.raw[:70],65,2)[0],.05)
        with self.assertRaises(ValueError):
            f.features(self.raw[:70],65,2,15)
        self.raw[70:,2,3]=1
        self.assertAlmostEqual(f.features(self.raw[:70],65,2)[1],0.)

    def test_ties_and_no_replacement_by_later(self):
        events={"a":{"fast":(65,"BTC"),"slow":(65,"ETH")},
                "b":{"fast":(70,"BTC"),"slow":(65,"ETH")},
                "c":{"fast":(20,"BTC")},"d":{"slow":(80,"XRP")}}
        signals,origin=z.calendar(events,["a","b","c","d","e"],"either")
        self.assertEqual(origin,dict(a="fast",b="slow",c="fast",d="slow"))
        self.assertEqual(signals["a"]["signal"]["asset"],"BTC")
        self.assertIsNone(signals["e"]["signal"])
        self.assertEqual(signals["b"]["signal"]["immediate"],65)

    def test_last_allowed(self):
        self.raw[64,:,3]=100.
        self.raw[1339,:4,3]=95.
        self.assertIsNone(s.select(self.raw,60))
        self.raw[1334,:4,3]=95.
        self.assertEqual(s.select(self.raw,60),(1335,m.ASSETS[0]))

    def test_split_collision(self):
        pnl={"either_learned":[1.,2.,3.],"fast_learned":[0.,1.,4.]}
        events={0:{"slow":(65,"BTC")},1:{"fast":(70,"BTC"),"slow":(65,"ETH")},2:{"fast":(20,"BTC")}}
        effects=z.effects(list(events),events,pnl)
        self.assertEqual(effects["new"]["gain"],1.)
        self.assertEqual(effects["replaced"]["gain"],1.)
        self.assertEqual(effects["kept"]["gain"],-1.)
