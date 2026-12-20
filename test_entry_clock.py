import unittest
from unittest.mock import patch

try:
    import numpy as np
except ImportError:
    np=None
else:
    from entry_clock import build
    from entry_clock_audit import match,TIMES
    from exits import Order
    from market import STEP
    from spot_archive import DAY


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class ClockTests(unittest.TestCase):
    def test_calendar_requires_all_fills_and_balanced_debits(self):
        rows=[dict(day="2025-01-02",scheduled_utc=h,paid="100",sold="99",net="-1") for h in TIMES]
        self.assertEqual(TIMES,("00:15","04:15","08:15","12:15","16:15","19:45"))
        self.assertEqual(len(match(rows)),1)
        self.assertEqual(match(rows[:-1]),{})
        with self.assertRaises(ValueError):
            match(rows+[rows[-1]])
        rows[0].update(paid="0",sold="0",net="0")
        self.assertEqual(match(rows),{})
        rows[0]["net"]="1"
        with self.assertRaises(ValueError):
            match(rows)

    def test_preserve_tie_and_later_primary(self):
        def order(t):
            return Order("ETHUSDT",t,100.,1000.,.1)
        signals=[order(k*DAY+STEP) for k in range(3)]
        later=DAY+4*STEP
        primary={STEP:[order(STEP)],later:[order(later)]}
        original={("ETHUSDT",STEP):"main"}
        with patch("entry_clock.extra_orders",return_value=signals),patch(
                "entry_clock.window",return_value=np.zeros((1400,8))) as window:
            plan,bars=build(None,primary,original,0,{2*DAY})
        self.assertEqual(window.call_count,1)
        self.assertEqual(len(plan),2)
        self.assertIsNone(plan[0][0][2])
        self.assertEqual(bars["ETHUSDT",STEP],"main")
        self.assertEqual(plan[1][0][2].switch_signal,30)
        self.assertEqual(plan[1][1][0],later)
        self.assertEqual(bars["ETHUSDT",DAY+STEP].shape,(241,8))
