import unittest
from coverage25 import stretches,episodes,seconds


class CoverageTests(unittest.TestCase):
    def test_merge_common_pause_across_accounts_and_assets(self):
        rows={(23,'BTC'):[0,20000,25000,45000],(24,'ETH'):[19000,40000],
              (25,'BTC'):[100000,120000]}
        groups=list(episodes(stretches(rows,0,120000)))
        self.assertEqual(list(map(seconds,groups)),[45.,20.])
        self.assertEqual(len(groups[0]),3)

    def test_distinct_pauses_if_one_real_sample_separates_them(self):
        groups=list(episodes(stretches({(23,'SOL'):[0,20000,40000]},0,40000)))
        self.assertEqual(len(groups),2)

    def test_clip_to_shared_window_and_ignore_short_gaps(self):
        rows={(23,'SOL'):[0,15000,35000,36000,100000]}
        gaps=list(stretches(rows,20000,50000))
        self.assertEqual([(i.start,i.end) for i in gaps],[(20000,35000),(36000,50000)])
