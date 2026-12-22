import unittest
from unittest.mock import patch
import numpy as np
import evaluate106 as e
from evaluate106 import l
from test_fills93 import market


class Recovery(unittest.TestCase):
    def setUp(self):
        self.rows=[(f"2022-01-{i+1:02d}",20,"BTC",np.array([i,1.]),float(i-4))
                   for i in range(10)]

    def test_strict_clock_and_no_duplicates(self):
        for day in ("2024-03-31","2024-04-01","2022-01-09"):
            with self.assertRaises(ValueError):
                l.fit(self.rows+[(day,*self.rows[-1][1:])])

    def test_same_signal_ignores_future_prices_and_confirmation(self):
        raw=np.full((1440,8),100.)
        raw[19,2:4]=94.
        ev=dict(immediate=20,drop=-.06,breadth=4,asset="BTC",confirmed=30)
        events={"2024-04-03":dict(signal=ev,excluded=False)}
        with patch.object(l.r,"raw_event",return_value=raw):
            x=list(l.samples(events,"USDC"))[0]
            raw[20:]=np.nan
            ev["confirmed"]=None
            y=list(l.samples(events,"USDC"))[0]
        np.testing.assert_array_equal(x[3],y[3])
        self.assertIsNone(y[-1])
        self.assertAlmostEqual(x[3][0],-.06)
        self.assertEqual(x[3][3],0.)

    def test_optimality_and_intercept(self):
        model=l.fit(self.rows)
        net,prob=l.predict(self.rows,model)
        y=np.arange(10)-4.
        self.assertAlmostEqual(net.mean(),y.mean())
        self.assertAlmostEqual(prob.mean(),(y>0).mean())
        self.assertTrue((np.diff(prob)>0).all())
        self.assertTrue((np.diff(net)>0).all())
        z=l.design(np.stack([row[3] for row in self.rows]),model)
        for key,residual,scale in (("win",prob-(y>0),.125),("money",net-y,.5)):
            g=z.T@residual+np.r_[0.,scale*len(y)*np.array(model[key][1:])]
            np.testing.assert_allclose(g,0,atol=1e-9)
        self.assertEqual(l.design([[1e8,1]],model)[0,1],3.)

    def test_filter_never_retimes(self):
        days=e.s.dates("2024-04-01","2024-04-04")
        events={d:dict(signal=dict(immediate=20,confirmed=30,asset="BTC")) for d in days}
        markets={d:market((21,100,300,0),(81,102,300,1)) for d in days}
        scores=dict(zip(days,[(0.,.99),(-1.,.99),(1.,.4)]))
        acc=e.replay(events,markets,scores)
        filtered=acc["learned","normal","standard"].orders
        self.assertEqual(len(filtered),1)
        self.assertEqual(filtered[0][:3],(days[-1],20,"BTC"))
        self.assertEqual(len(acc["immediate","normal","standard"].orders),3)

    def test_missed_fills_are_zero_and_nonwins(self):
        self.assertEqual(l.value(market(),20,"BTC"),0)
        rows=[("d1",20,"BTC",1.,.75,0.),("d2",20,"BTC",2.,.9,1.)]
        stats=e.diagnostics(rows,dict(base_net=0,base_probability=.5))
        self.assertEqual(stats["at_least_75"]["wins"],1)
        self.assertEqual(stats["at_least_75"]["count"],2)
        self.assertAlmostEqual(stats["brier"],(.75**2+.1**2)/2)
