import unittest

try:
    import numpy as np
except ImportError:
    np=None
else:
    from btc_response import capacity,impulses,response,WINDOW
    from response_check import selected
    from response_account import take_profit
    from exits import Exit
    from spot_archive import DAY


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class ResponseTests(unittest.TestCase):
    def test_known_beta_uses_no_current_move_or_future_prices(self):
        x=np.tile([.004,-.004,.004,-.004],72)
        err=np.tile([.001,.001,-.001,-.001],72)
        returns=np.stack([x,1.5*x+err,.2*x+err,x+err,x-err])
        hist=np.exp(np.cumsum(np.column_stack([np.zeros(5),returns]),axis=1))
        end=WINDOW+65
        prices=np.full((5,end+100),np.nan)
        prices[:,end-1446:end-1:5]=hist
        prices[:,end-1]=hist[:,-1]*np.exp([.01,.006,.002,.01,.01])
        row=response(prices,65)
        self.assertEqual(row[:2],(1,2))
        self.assertAlmostEqual(row[6],1.5)
        self.assertAlmostEqual(row[5],.009)
        prices[:,end:]=100
        self.assertEqual(response(prices,65),row)
        prices[1,end-1]=hist[1,-1]*np.exp(.014)
        self.assertIsNone(response(prices,65))
        prices[0,end-6]=np.nan
        with self.assertRaises(ValueError):
            response(prices,65)

    def test_pressure_and_volume_are_closed_before_entry(self):
        data=np.ones((WINDOW,8))
        data[:,7]=.5
        data[60:65,5]=2.
        data[60:65,7]=1.2
        data[64,3]=1.01
        first=next(impulses(data))
        self.assertEqual(list(impulses(data[:64])),[])
        self.assertEqual(list(impulses(data[:65])),[first])
        self.assertEqual(first[:2],(65,"up"))
        self.assertAlmostEqual(first[2],2.)
        data[65:,5]*=10.
        self.assertEqual(first,next(impulses(data)))
        data[64,3]=.99
        self.assertFalse(any(d==65 for d,*_ in impulses(data)))
        data[60:65,7]=.8
        self.assertEqual(next(impulses(data))[:2],(65,"down"))
        raw=np.full((2*WINDOW,8),1000.)
        raw[WINDOW+60:,5]=np.nan
        self.assertEqual(capacity(raw,65),20.)

    def test_first_signal_per_day_and_primary_policy(self):
        events=[dict(t=DAY+2,direction="down"),dict(t=4,direction="down"),dict(t=2,direction="up")]
        self.assertEqual(selected(events,"first"),[events[2],events[0]])
        self.assertEqual(selected(events,"down"),[events[1],events[0]])
        merged=[[(1,[],Exit("impulse",switch_signal=45)),(2,[],None)],[(3,[],Exit("extra"))]]
        plan=take_profit(merged)
        self.assertEqual(plan[0][0][2],Exit("impulse",switch_signal=45,target=.006))
        self.assertEqual(plan[0][1],merged[0][1])
        self.assertEqual(plan[1],merged[1])
