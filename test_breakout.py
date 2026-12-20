import unittest

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from breakout import scan, batches, merge
    from breakout_minute import combine
    from exits import Order
    from market import STEP
    from spot_archive import DAY


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class BreakoutTests(unittest.TestCase):
    def setUp(self):
        a=self.panel=np.full((6,4,192),100.)
        a[4]=100000.
        a[5]=50000.
        a[4,0,96]=400000.
        a[5,0,96]=240000.
        a[1:2,:,96:98]=102.
        a[3,:,96:98]=101.
        a[3,3,97]=100.

    def events(self):
        return list(scan(self.panel,96,0,DAY))

    def test_require_two_closes_and_breadth(self):
        t,ids,count=self.events()[0]
        self.assertEqual((t,list(ids),count),(96,[0],3))
        self.panel[3,0,97]=100.
        self.assertEqual(self.events(),[])

    def test_volume_and_high_are_lagged(self):
        self.panel[5,0,96]=220000.
        self.assertEqual(self.events(),[])
        self.panel[5,0,96]=240000.
        self.panel[1,0,0]=101.
        self.assertEqual(self.events(),[])

    def test_future_changes_do_not_change_orders(self):
        def orders():
            return batches(self.panel,["BTC","ETH","SOL","ADA"],self.events(),3,0)
        expected=orders()
        self.assertEqual(expected[DAY][0].time,DAY+2*STEP)
        self.panel[1:,:,98:]=1.
        self.panel[0,:,99:]=1.
        self.assertEqual(orders(),expected)

    def test_first_signal_wins(self):
        a=Order("BTCUSDT",STEP*3,100.,100.,.2)
        b=Order("SOLUSDT",STEP*4,100.,100.,.2)
        self.assertEqual(merge({0:[b]},{},{0:[a]})[1],{0:[a]})
        self.assertEqual(merge({0:[a]},{},{0:[b]})[1],{})
        self.assertEqual(merge({0:[b]},{0:[]},{0:[a]})[1],{})
        self.assertEqual(combine([(b.time,[b])],[(a.time,[a])]),[(a.time,[a])])
        with self.assertRaises(ValueError):
            combine([(a.time,[a])],[(b.time,[b])])
