import unittest

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from exits import Order, Exit, simulate, MARKETS
    from market import STEP
    from reversal_timing import MINUTE, delay, schedule, RULES
    from timing_learn import choose, LOOKBACK
    from test_exits import candle


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class TimingTests(unittest.TestCase):
    def test_closed_confirmation_and_deadline(self):
        x=[candle(100)]*16
        x[0]=(100,101,100,101,100,100,1,50)
        x[1]=(100,100,99,99,100,100,1,60)
        x[15]=(100,101,100,101,100,100,1,60)
        self.assertEqual(delay("green",x),1)
        self.assertEqual(delay("buyers",x),2)
        self.assertIsNone(delay("both",x))
        self.assertEqual(delay("fallback",x),15)
        x[3]=x[15]
        self.assertEqual(delay("both",x),4)
        x[4:]=[candle(80)]*12
        self.assertEqual(delay("both",x),4)

    def test_independent_entry_times_keep_one_cash_base(self):
        a=Order("BTCUSDT",0,100,3000,.2)
        b=Order("ETHUSDT",3*MINUTE,100,3000,.2)
        group=[(0,[(a,[candle(100)]*301),(b,[candle(100)]*298)])]
        curves=[]
        row,ledger,_=simulate(group,Exit("time"),MARKETS[0],stagger=True,
                              record=lambda t,x:curves.append(x))
        self.assertEqual(ledger[1][1],"1970-01-01 00:04")
        self.assertEqual(ledger[1][2],"1970-01-01 03:37")
        self.assertAlmostEqual(ledger[0][5],ledger[1][5])
        self.assertAlmostEqual(curves[0][4]-10000,2*(curves[0][1]-10000))
        self.assertAlmostEqual(row[4],sum(x[-1] for x in ledger)/10000)
        with self.assertRaises(ValueError):
            simulate([(0,[(b,[candle(100)]*298)])],Exit("time"),MARKETS[0],stagger=True)

    def test_signal_capacity_is_independent_of_waiting_bar(self):
        signal=Order("BTCUSDT",0,100.,250.,.2)
        planned=Order("BTCUSDT",STEP,101.,2000.,.2)
        cache={("BTCUSDT",STEP):(signal,[candle(100)]*301)}
        book=[(STEP,[(planned,[candle(101)]*286)])]
        t,b=next(schedule("same_cap",book,cache,{}))
        self.assertEqual(t,STEP)
        self.assertEqual(b[0][0].capacity,250.)
        self.assertEqual(len(b[0][1]),286)

    def test_learner_ignores_future_outliers_and_requires_stress_gain(self):
        def gains(x):
            return {(r,m.label):x if r=="buyers" else 0. for r in RULES for m in MARKETS[:2]}
        h={f"2024-01-{i+1:02d}":gains(0.) for i in range(LOOKBACK)}
        h["2024-01-01"]=gains(.20)
        self.assertEqual(choose(h,"2024-02")[0],"original")
        h["2024-01-02"]=gains(.01)
        h["2024-01-02"]["buyers","thin"]=-.01
        self.assertEqual(choose(h,"2024-02")[0],"original")
        h["2024-01-02"]=gains(.01)
        choice=choose(h,"2024-02")
        self.assertEqual(choice[0],"buyers")
        h["2024-02-01"]=gains(-.99)
        h["2024-03-01"]=gains(-.99)
        self.assertEqual(choose(h,"2024-02"),choice)
