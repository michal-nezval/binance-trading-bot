import unittest

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from exits import Order, trigger
    from market import stamp
    from recovery import DAY, MINUTE, Underwater, starts, repeat_sizes, VARIANTS
    from rolling_report import hold


@unittest.skipIf(np is None,"Historical replay requires NumPy")
class RecoveryTests(unittest.TestCase):
    def test_calendar_boundaries(self):
        windows=starts(stamp("2022-01-01"),stamp("2026-12-01"))
        self.assertEqual(len(windows),48)
        self.assertEqual(windows[-1],(stamp("2025-12-01"),stamp("2026-12-01")))
        self.assertEqual(windows[13][1]-windows[13][0],365*DAY)
        self.assertEqual(windows[14][1]-windows[14][0],366*DAY)
        self.assertFalse(starts(stamp("2021-02-01"),stamp("2022-01-01")))

    def test_inactive_days_recovery_and_unfinished(self):
        trace=Underwater()
        trace.record(0,np.array([10000.,11000.,9900.,10500.]))
        trace.record(DAY,np.array([8800.,11000.,12000.,11900.]))
        trace.finish(2*DAY,False)
        self.assertAlmostEqual(trace.max_dd,.2)
        self.assertEqual(trace.deepest[:3],(2*MINUTE,DAY+MINUTE,DAY+2*MINUTE))
        self.assertEqual(trace.deepest[-2:],(1.,True))
        self.assertFalse(trace.episodes[-1][-1])
        self.assertEqual(trace.episodes[-1][2],2*DAY)

    def test_wait_for_closed_minute_and_prioritize_stop(self):
        bars=[(109,110,108,109),(105,106,103,104),(80,81,79,80)]
        self.assertIsNone(trigger(VARIANTS[2],100,109,bars,1,1))
        self.assertEqual(trigger(VARIANTS[2],100,109,bars,2,2),"giveback")
        self.assertIsNone(trigger(VARIANTS[1],100,109,bars,2,2))
        self.assertEqual(trigger(VARIANTS[2],100,109,bars,3,3),"stop")

    def test_repeated_trends_reset_after_gap_and_at_start(self):
        book=[(d*DAY,[(Order("BTCUSDT",d*DAY,1.,2000.,.20),[])]) for d in (1,2,3,4,6)]
        trends={d*DAY for d in (1,2,4,6)}
        def result(g):
            return [round(batch[0][0].weight,2) for _,batch in repeat_sizes(g,trends,True)]
        self.assertEqual(result(book),[.10,.30,.20,.10,.10])
        self.assertEqual(result(book[1:]),[.10,.20,.10,.10])

    def test_btc_fees_at_both_ends(self):
        panel=np.ones((4,1,96))
        panel[3,0,-1]=2
        net,dd=hold(panel,0,0,DAY,0)
        self.assertAlmostEqual(net,2*.999/1.001-1)
        self.assertAlmostEqual(dd,1-.999/1.001)
        panel[3,0,-1]=np.nan
        with self.assertRaises(ValueError):
            hold(panel,0,0,DAY,0)
