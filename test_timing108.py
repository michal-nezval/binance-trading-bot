import unittest
import numpy as np
from test_fills93 import market
import timing108 as t
from execution108 import WINDOWS,SEC,MIN,buy,order,Window,o


class Timing(unittest.TestCase):
    def test_fraction_does_not_consume_a_phantom_print(self):
        cap=124.5329094438592/((1+.001)*(1+.0015))
        sizes=np.array([7278.69055,29999.08282,468.63])
        side=o.f.Ladder(np.array([1,2,3]),sizes,sizes)
        used,_,times,_=t.check108.take(side,0,4,cap,.005)
        self.assertEqual(used,cap)
        self.assertEqual(times,[1,2])

    def test_windows_32bit_minute_boundary(self):
        for rule in WINDOWS.values():
            times=35*MIN+np.array([rule.start,rule.end],dtype=np.int64)*SEC
            side=o.f.Ladder(times,np.full(2,1000.),np.array([5.,10.]))
            chosen=buy(side,35,125.,rule)
            self.assertEqual(int(chosen.first_us),int(times[0]))
            self.assertEqual(int(chosen.last_us),int(times[0]))

    def test_microsecond_cutoff_and_fraction(self):
        times=np.array([20*MIN+15*SEC-1,20*MIN+15*SEC,21*MIN-1,21*MIN])
        side=o.f.Ladder(times,np.full(4,1000.),np.array([5.,10.,20.,40.]))
        chosen=buy(side,20,15.,WINDOWS["early"])
        self.assertAlmostEqual(float(chosen.used),15.)
        self.assertAlmostEqual(float(chosen.got),.2)
        self.assertEqual(int(chosen.first_us),times[1])
        self.assertEqual(int(chosen.last_us),times[2])
        later=buy(side,20,125.,WINDOWS["normal"])
        self.assertAlmostEqual(float(later.got),.4)
        self.assertEqual(int(side.boundaries[21]),3)

    def test_first_minute_stop_and_delayed_exit(self):
        tape=market((20.25,100,300,0),(21,96,300,1),(22,95,300,1),(24,94,300,1),risk=20)
        early=order(tape,20,125,WINDOWS["early"])
        self.assertEqual((early.trigger,early.sale,early.last),(21,22,22))
        late=order(tape,20,125,WINDOWS["early_slow_sale"])
        self.assertEqual((late.trigger,late.sale,late.last),(21,24,24))
        self.assertGreater(early.net,late.net)
        self.assertIsNone(order(tape,20,125,WINDOWS["middle"]))
        outcome=t.check108.transaction(tape,20,125,WINDOWS["early"])
        np.testing.assert_allclose(outcome[-1],early.marks)

    def test_partial_sale_and_halt(self):
        tape=market((20.5,100,20,0),(81,103,10,1),(83,100,5,1))
        events={d:dict(signal=dict(immediate=20,asset="BTC")) for d in ("2024-04-01","2024-04-02")}
        markets={d:tape for d in events}
        acc=t.x.replay(events,markets,"early")
        self.assertEqual(len(acc.orders),1)
        self.assertTrue(acc.halt.startswith("inventory"))
        self.assertEqual(acc.ledger[0][-1].last,1439)
        self.assertEqual(t.check108.verify(events,markets,{("immediate","early","standard"):acc}),1)

    def test_attribution_handles_interaction(self):
        daily={k:np.array([v]) for k,v in dict(normal=5,slow_buy=1,slow_sale=3,late=0,
                                             half=2,higher_slip=4,thin=1).items()}
        x=t.attribution(daily)
        self.assertEqual(x,dict(entry=-3.5,sale=-1.5,volume=-3.,slippage=-1.))
        with self.assertRaises(ValueError):
            Window(30,90)

    def test_book_missing_or_available(self):
        self.assertIsNone(t.depth108.levels(np.full(20,np.nan)))
        x=np.array([[101+i,2,100-i,3] for i in range(5)],dtype=float).ravel()
        levels=t.depth108.levels(x)
        self.assertEqual(levels[3:],[202,300,1030,1470])
        x[0]=99.
        with self.assertRaises(ValueError):
            t.depth108.levels(x)
