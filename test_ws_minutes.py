import unittest

import numpy as np

from ws_minutes import DAY,MONDAY,N,Rule,calendar,signals,simulate


def bars():
    return np.tile([100.,100.,100.,100.,1000.,100000.,20.,50000.],(1,N,1))


class MinuteTests(unittest.TestCase):
    def test_completed_bars_and_flow(self):
        x=bars()
        x[0,0,1]=101.
        x[0,14,1:4]=[100.3,100.,100.3]
        price,flow=signals(x)
        self.assertEqual(np.flatnonzero(price).tolist(),[14])
        self.assertFalse(flow.any())
        x[0,14,7]=56000
        x[0,15:,1:4]=[200,1,150]
        self.assertTrue(signals(x)[1][0,14])
        x[0,5,5]=0
        self.assertFalse(signals(x)[1][0,14])

    def test_final_signal_and_late_exit(self):
        x=bars()
        x[0,1360,1]=101.
        x[0,1373,1:4]=[100.2,100.,100.2]
        x[0,1374,1:4]=[100.3,100.,100.3]
        self.assertEqual(np.flatnonzero(signals(x)[0]).tolist(),[1373])
        orders,_,_=simulate(x,[(1373,0)],Rule("late",delay=3),10000.,0)
        self.assertEqual(orders[0][1:6],[1374,1377,1435,1438,"time"])

    def test_entry_delay_stop_and_target_priority(self):
        x=bars()
        x[0,15,0]=90.
        x[0,16,1:4]=[104.,98.,103.]
        x[0,18,0]=98.
        orders,cash,_=simulate(x,[(14,0)],Rule("price"),10000.,0)
        self.assertEqual(orders[0][1:6],[15,16,17,18,"stop"])
        self.assertAlmostEqual(cash-10000,orders[0][-2])
        self.assertLess(orders[0][-2],-2.5)

    def test_shared_daily_limit_cooldown_and_no_fill(self):
        x=bars()
        x[0,16,5]=0
        events=[(i,0) for i in [14,15,31,44,140,240,360]]
        orders,_,_=simulate(x,events,Rule("price"),10000.,0)
        self.assertEqual(len(orders),3)
        self.assertEqual(orders[0][2],33)
        self.assertTrue(all(b[1]>=a[4]+30 for a,b in zip(orders,orders[1:])))

    def test_calendar_no_trade_weeks_and_missing_day(self):
        rows=[[MONDAY+i*DAY,0,0,0,0.] for i in range(21) if i!=9]
        rows[-1][1:]=[1,1,1,2.]
        self.assertEqual(calendar(rows),[[MONDAY,0,0,0,0,0.],[MONDAY+14*DAY,1,1,1,1,2.]])
