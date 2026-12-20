import unittest
from io import BytesIO
import numpy as np
from shock62 import ASSETS,LIMIT,market,episodes,recent,stamp
from audit62 import independent
from capacity64 import capacity,SHARE
from prints65 import aggregate
from replay65 import fill,prices,rates


class Shocks(unittest.TestCase):
    def test_one_opportunity_per_shock_and_confirmation_at_reset(self):
        med = np.array([-.012,-.014,-.003,.001,-.017,.02,.025])
        a = np.array([8,1,1,6,6,8,7])
        x = episodes(np.ones(7,bool),med,np.full(7,7),np.full(7,7),a,med)
        self.assertEqual(x["drop"],[(0,0),(4,4)])
        self.assertEqual(x["rebound"],[(3,0),(5,4)])
        self.assertEqual(x["rise"],[(5,5)])

    def test_gap_cancels_pending_event(self):
        out = episodes([True,False,True],[-.011,-.01,-.003],[8,8,7],[0,0,1],[0,0,7],[0]*3)
        self.assertEqual(out["drop"],[(0,0)])
        self.assertEqual(out["rebound"],[])
        self.assertEqual(recent([(2,2)],18).nonzero()[0].tolist(),list(range(2,17)))

    def test_market_never_uses_current_minute(self):
        data = np.tile([100.,1e5,1e5,100.],(1446,len(ASSETS),1))
        data[5,:,3] = 98.
        original = market(data[:6],data[6:])
        self.assertEqual(episodes(*original)["drop"][0],(0,0))
        data[6:,:,3] *= .5
        revised = market(data[:6],data[6:])
        self.assertEqual(len(revised[0]),LIMIT)
        for old,new in zip(original,revised):
            self.assertEqual(old[0],new[0])

    def test_raw_trigger_parity(self):
        rng = np.random.default_rng(625)
        data = np.tile([100.,1e4,1e4,100.],(1446,len(ASSETS),1))
        data[:,:,3] = 100*np.exp(np.cumsum(rng.normal(0,.007,(1446,1))+rng.normal(0,.001,(1446,8)),axis=0))
        data[334:340,0,1:3] = 0.
        raw = np.zeros((1446,len(ASSETS),8))
        raw[:,:,3] = data[:,:,3]
        raw[:,:,5] = data[:,:,1]+data[:,:,2]
        expected = independent(raw)
        got = [(k,i,j) for k,v in episodes(*market(data[:6],data[6:])).items() for i,j in v]
        self.assertEqual(sorted(expected),sorted(got))


class Liquidity(unittest.TestCase):
    def test_all_rolling_half_hours(self):
        volume = np.full(1440,1000.)
        self.assertAlmostEqual(capacity(volume),30000*SHARE)
        for offset in (0,79,1410):
            thin = volume.copy()
            thin[offset:offset+30] = 0.
            self.assertEqual(capacity(thin),0.)
        with self.assertRaises(ValueError):
            capacity(volume[1:])

    def test_print_units_and_side(self):
        for d,units in (("2024-12-31",1),("2025-01-01",1000)):
            t = stamp(d)*units
            lines = f"1,100,2,200,{t},False,True\n2,90,3,270,{t},True,True\n"
            out = aggregate(BytesIO(lines.encode("ascii")),d)
            np.testing.assert_array_equal(out[0],[2.,200.,3.,270.,2.])
            self.assertFalse(out[1:].any())
            with self.assertRaises(ValueError):
                aggregate(BytesIO(lines.replace("2,90","4,90").encode("ascii")),d)

    def test_side_dependent_prices_and_partial_liquidation(self):
        amounts = np.tile([1000.,101000.,1000.,99000.,2.],(1440,1))
        amounts[46,2:4] = 0.
        close = np.full(1440,100.)
        close[[14,29,44]] = [102.,101.,100.]
        old = fill(prices(amounts,close,True),0,125.,"normal")
        new = fill(prices(amounts,close),0,125.,"normal")
        self.assertEqual(new[1],47)
        self.assertAlmostEqual(new[4],125/(101*rates("normal")[2]))
        self.assertAlmostEqual(new[6],new[4]*99)
        self.assertLess(new[7],old[7])


if __name__=="__main__":
    unittest.main()
