import unittest

import numpy as np

from midnight_wave import signal


class SecondWaveTest(unittest.TestCase):
    def setUp(self):
        self.bars=np.full((1411,8),101.)
        self.bars[29,3]=99.
        self.bars[59,3]=100.

    def test_wait_starts_when_last_minute_of_sales_ends(self):
        self.assertEqual(signal(self.bars,14,100,"clock",None),30)
        self.assertEqual(signal(self.bars,15,100,"clock",None),45)
        self.assertEqual(signal(self.bars,15,100,"retest",None),60)
        self.assertEqual(signal(self.bars,15,100,"reclaim",None),75)

    def test_primary_announcement_prevents_even_simultaneous_entry(self):
        self.assertIsNone(signal(self.bars,15,100,"reclaim",75))
        self.assertIsNone(signal(self.bars,15,100,"retest",45))
        self.assertEqual(signal(self.bars,15,100,"retest",75),60)

    def test_final_entry_at_2230_utc(self):
        self.assertEqual(signal(self.bars,1319,100,"clock",None),1335)
        self.assertIsNone(signal(self.bars,1320,100,"clock",None))

    def test_requires_close_on_new_side_and_ignores_future(self):
        self.bars[44,3]=100
        self.assertEqual(signal(self.bars[:75],10,100,"reclaim",None),75)
        self.assertEqual(signal(self.bars[:30],10,100,"retest",None),30)
