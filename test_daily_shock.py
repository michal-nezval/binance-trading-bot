import unittest

try:
    import numpy as np
except ImportError:
    np=None


@unittest.skipIf(np is None,"Historical signal tests use NumPy")
class ShockTests(unittest.TestCase):
    def setUp(self):
        self.bars=np.tile([100.,100.,100.,100.,1.,100.,5.,50.],(4,1440,1))

    def test_isolated_recovery_with_sellers(self):
        from daily_shock import signals
        self.bars[2,59,:4]=98.
        self.bars[2,60]=[98.,98.5,97.,98.3,4.,392.,13.,150.]
        hits=dict(signals(self.bars))
        for mode in ("all","relative","absorb"):
            self.assertEqual(hits[mode,.015],(61,2))
        self.assertNotIn(("broad",.015),hits)
        self.assertNotIn(("buyers",.015),hits)
        self.bars[:,61:,3]=40.
        self.assertEqual(dict(signals(self.bars))["absorb",.015],(61,2))

    def test_market_drop_with_buyers_and_tie(self):
        from daily_shock import signals
        self.bars[:,59,:4]=96.
        self.bars[:,60]=[96.,97.,95.,97.,4.,384.,30.,220.]
        hits=dict(signals(self.bars))
        self.assertEqual(hits["broad",.03],(61,0))
        self.assertEqual(hits["buyers",.03],(61,0))
        self.assertNotIn(("relative",.03),hits)

    def test_low_volume_and_invalid_series(self):
        from daily_shock import signals
        self.bars[:,60,:4]=93.
        self.assertFalse(dict(signals(self.bars)))
        self.bars[2,0,3]=np.nan
        with self.assertRaises(ValueError):
            list(signals(self.bars))
