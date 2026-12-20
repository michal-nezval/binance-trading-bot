import unittest

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from walkforward import Events, candidates, predict, targets, replay, CAPITAL, STEP, ORIGIN


@unittest.skipIf(np is None,"Offline experiment requires NumPy")
class WalkTest(unittest.TestCase):
    def setUp(self):
        self.a = np.full((6,2,288),100.)
        self.a[4] = 3_000_000
        self.a[5] = 1_500_000
        self.a[:4,0,120] = 91
        self.a[4:,0,120] *= 4

    def test_features_use_only_closed_history(self):
        events = candidates(self.a)
        self.assertEqual(list(events.time), [120])
        self.assertTrue(events.shock[0])
        self.a[:4,:,121:] *= 2
        np.testing.assert_array_equal(candidates(self.a).features[0],events.features[0])
        self.a[:,:,30] = np.nan
        self.assertEqual(len(candidates(self.a).time),0)

    def test_relative_only_and_volume_gate(self):
        self.a[:4,0,120] = 95
        self.a[:4,1,120] = 105
        e = candidates(self.a)
        self.assertTrue(e.peer[0])
        self.assertFalse(e.shock[0])
        self.a[4,0,120] -= 1
        self.assertFalse(candidates(self.a).peer[0])

    def test_first_complete_window_and_reserve(self):
        self.a[:4,0,96] = 90
        self.a[4:,:,0:96] /= 100
        e = candidates(self.a)
        self.assertEqual(e.time[0],96)
        account,_ = replay(self.a,("A","B"),e,e.peer,96,288,reserve=.01)
        self.assertAlmostEqual(account.trades[0].position.basis,300*account.plan.costs.buy)

    def test_past_labels_only(self):
        t = 96*np.arange(60)
        e = Events(t, t*0, np.ones((60,1)), t==1, t==2)
        y = np.full(60,.02)
        y[30:] = -.08
        scores, history = predict(e,y,[30*96,45*96,60*96])
        self.assertTrue(np.all(np.isnan(scores[:30])))
        np.testing.assert_allclose(scores[30:45],.02)
        self.assertLess(scores[-1],0)
        self.assertEqual(history[1][2],45)

    def test_gap_stop_target_matches_portfolio(self):
        self.a[:4,0,123] = 88
        e = candidates(self.a)
        account, daily = replay(self.a, ("A","B"), e, e.peer, 96,288)
        trade, = account.trades
        self.assertEqual(trade.position.entry,ORIGIN+122*STEP)
        self.assertEqual(trade.exit,ORIGIN+123*STEP)
        self.assertAlmostEqual(trade.pnl/trade.position.basis, targets(self.a,e)[0])
        self.assertAlmostEqual(daily[0],trade.pnl/CAPITAL)
        self.assertEqual(daily[1],0.)

    def test_first_group_and_forced_close(self):
        self.a[:4,:,120] = 100
        self.a[4:,0,120] /= 4
        self.a[:4,:,183:185] = 90
        self.a[4:,:,183:185] *= 5
        self.a[:4,:,191] = 105
        self.a[:4,:,192] = 50
        e = candidates(self.a)
        account, _ = replay(self.a, ("A","B"), e, e.peer, 96,288)
        self.assertEqual(len(account.trades),2)
        for trade in account.trades:
            self.assertEqual(trade.position.signal,ORIGIN+183*STEP)
            self.assertEqual(trade.exit,ORIGIN+191*STEP)
            self.assertAlmostEqual(trade.pnl/trade.position.basis, targets(self.a,e)[0])
