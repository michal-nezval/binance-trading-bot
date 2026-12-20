import unittest

try:
    import numpy as np
except ImportError:
    np = None

if np is not None:
    from market import stamp
    from minute_spot import parse, MINUTE
    from micro import Case, signals, execution, simulate


@unittest.skipIf(np is None,"Minute research requires NumPy")
class MicroTests(unittest.TestCase):
    def setUp(self):
        self.a = np.array([100.,100.,100.,100.,10000,1_000_000,100,500_000])[:,None].repeat(1440,1)
        self.a[:4,60]=94
        self.a[4:,60] *= 4
        self.a[4,60] = self.a[5,60]/94

    def test_signal_uses_prior_hour_and_activity(self):
        self.assertEqual(list(signals(self.a,Case())[0]),[60])
        self.assertFalse(len(signals(self.a,Case(activity=10))[0]))
        self.a[6,60]=1001
        self.assertEqual(list(signals(self.a,Case(activity=10))[0]),[60])
        self.a[5,60]-=.01
        self.assertFalse(len(signals(self.a,Case())[0]))

    def test_no_future_feature(self):
        self.a[:,61:]*=10
        self.assertEqual(signals(self.a,Case())[0][0],60)
        self.a[:,1]=np.nan
        self.assertFalse(len(signals(self.a,Case())[0]))

    def test_latency_and_stop(self):
        self.a[:4,61]=45.
        self.a[2,62]=88.
        self.a[:4,63]=87.
        self.a[5,63]=870_000
        marks,details=execution(self.a,60,3500,Case())
        self.assertAlmostEqual(details[1],3500)
        self.assertEqual(details[3:6],(100.,63,"stop"))
        self.assertLess(marks[-1], -455)
        self.assertEqual(marks[-1],marks[1])

    def test_limit_and_unsold_penalty(self):
        self.a[4:6,62]=[100,10000]
        self.a[4:6,63:]=0
        marks,d=execution(self.a,60,3500,Case())
        self.assertEqual(d[2],2.)
        self.assertEqual(d[-1],2.)
        self.assertEqual(marks[-1],-d[1])

    def test_concurrent_trades_and_cooldown(self):
        a=self.a
        a[:,90]=a[:,60]
        a[:,1410]=a[:,60]
        stats,ledger,daily=simulate({"ETH":a,"SOL":a},Case(),stamp("2025-01-01"))
        self.assertEqual(stats[:3],[2,2,1])
        self.assertEqual(ledger[0][4],"2025-01-01 01:02")
        self.assertAlmostEqual(daily[-1],10000+sum(r[-1] for r in ledger))

    def test_time_units_and_gap(self):
        start=stamp("2025-01-01")
        for unit in (1,1000):
            row=f"{start*unit},100,100,100,100,1,{(start+MINUTE)*unit-1},100,42,0.5,50,0"
            self.assertEqual(parse(row.encode(),start,start+MINUTE)[0,6],42)
            with self.assertRaises(ValueError):
                parse(row.encode(),start,start+2*MINUTE)

    def test_rolling_signal_and_grid(self):
        a=np.tile(self.a,(1,2))
        a[:4,:]=100
        a[5,:]=100000
        a[:4,1500:1515]=90
        a[5,1500:1515]=10000000
        self.assertEqual(list(signals(a,Case(rolling=True))[0]),[1500])
        self.assertEqual(list(signals(a,Case(rolling=True,grid=15))[0]),[1514])
        a[:,1453]=np.nan
        self.assertFalse(len(signals(a,Case(rolling=True))[0]))

    def test_synchronous_shocks_require_same_minute(self):
        from micro_market import market_events
        a,b = np.zeros(1440,dtype=bool),np.zeros(1440,dtype=bool)
        a[[5,400,1400]]=True
        b[[6,400,1400]]=True
        raw={"ETH":(a,a,a),"SOL":(b,b,b)}
        both = market_events(raw,Case(delay=15),2)
        self.assertEqual(list(both["SOL"][0]),[400])
        one = market_events(raw,Case(delay=15),1)
        self.assertEqual(list(one["ETH"][0]),[5,400])

    def test_attribution_reconciles(self):
        from micro_costs import costs
        from engine import Costs
        c=Costs()
        row=dict(qty=1,vwap=100,paid=100*c.buy,pnl=101*c.sell-100*c.buy)
        gross,fees,slip,net=costs(row,c.slip)
        self.assertAlmostEqual(gross,1)
        self.assertAlmostEqual(slip,.1005)
        self.assertAlmostEqual(net,gross-fees-slip)
