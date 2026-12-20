import unittest
import numpy as np

import models26 as m
from review26 import replay, MIN


class Models26(unittest.TestCase):
    def test_calendar_window_excludes_future_and_unfilled(self):
        cut = 400*m.DAY
        train = np.zeros((5, 6))
        train[:, 0] = [cut-30*m.DAY-1, cut-30*m.DAY, cut-10, cut-6, cut]
        train[:, 2] = train[:, 0]+6
        train[:, 3] = [1, 1, 0, 1, 1]
        self.assertEqual(m.training(train, cut, 30)[:, 0].tolist(), [cut-30*m.DAY])

    def test_specialists_need_both_history_and_count(self):
        x = np.zeros((1200, 21))
        x[:600, -2] = 1
        x[600:, -1] = 1
        test = np.vstack((x[0],x[-1],np.zeros(21)))
        day = np.r_[np.arange(600) % 20, np.zeros(600)]
        def fake(name, x, y, future):
            self.assertTrue(np.all(x[:, -2] == 1))
            return np.full(len(future), y.mean())
        pred, used = m.specialize("stub", x, x[:, -2], day, test, np.zeros(3), fake)
        np.testing.assert_array_equal(pred, [1,0,0])
        np.testing.assert_array_equal(used, [True,False,False])

    def test_lock_one_per_family_by_error_not_trade_outcome(self):
        errors = {(k,w): [1 if w==90 else 2, 100] for k in m.NAMES for w in m.WINDOWS}
        errors["lightgbm_phase",180] = [.5,100]
        winners = m.select(errors)
        self.assertIn(("lightgbm_phase",180), winners)
        self.assertEqual(len(winners),5)
        self.assertEqual(winners[0],("mean",90))

    def test_failed_attempt_cooldown_and_daily_limit(self):
        times = [1,1,2,3,33,34,65,96,1442]
        rows = np.array([[t*MIN,0,(t+1)*MIN,125,1,0] for t in times])
        rows[0,2:5] = 0
        orders, dd = replay(rows, np.ones(len(rows)))
        self.assertEqual([r[0]//MIN for r in orders], [3,34,65,1442])
        self.assertEqual(dd,0)

    def test_no_trade_with_nonpositive_score_and_no_compounding_past_cap(self):
        rows = np.array([[i*60*MIN,0,(i*60+1)*MIN,125,pnl,0]
                         for i,pnl in enumerate((5,-2,1))])
        orders, dd = replay(rows, np.array([0,-1,0]))
        self.assertFalse(orders)
        orders, dd = replay(rows,np.ones(3))
        self.assertEqual(orders[-1][4],125)
        self.assertAlmostEqual(dd,200/10005)


if __name__ == "__main__":
    unittest.main()
