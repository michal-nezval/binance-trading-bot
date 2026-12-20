import unittest

try:
    import numpy as np
except ImportError:
    np=None


@unittest.skipIf(np is None,"Historical execution tests use NumPy")
class WaitingTests(unittest.TestCase):
    def test_primary_signal_has_no_effect_before_observation_and_latency(self):
        from exits import Exit,MARKETS,fill
        bars=[(100,100,100,100,1e6,100,1e4,5e5)]*241
        for market in (MARKETS[0],MARKETS[2]):
            changed,detail=fill(bars,250,1000,Exit("extra",lead=30,switch_signal=30),market)
            original,_=fill(bars,250,1000,Exit("extra",lead=30),market)
            np.testing.assert_array_equal(changed[:30+market.delay],original[:30+market.delay])
            self.assertEqual(detail[4],30+market.delay+4)
            self.assertEqual(detail[5],"switch")
            self.assertEqual(detail[6],0)

    def test_paired_omissions_use_same_days_on_both_accounts(self):
        from strength_report import paired_days
        from engine import CAPITAL
        log=[]
        summary={}
        for key,returns in (("0",[.1,0.,.05,0.]),("1",[.1,.2,0.,.1])):
            cash=CAPITAL
            for i,rate in enumerate(returns):
                log.append(dict(day=f"2023-01-{i+1:02d}",switch=key,pnl=cash*rate))
                cash*=1+rate
            summary[key,"full"]=dict(net=cash/CAPITAL-1,active=4,wins=2,cagr=0,dd=0,extra_net=0)
        result=paired_days(log,summary)
        self.assertEqual(result["day"],"2023-01-02")
        self.assertIsNone(result["streak"])
        self.assertAlmostEqual(result["relative"][1],1.1/1.05-1)
        self.assertAlmostEqual(result["relative"][2],1/1.05-1)

    def test_losing_streak_breaks_on_missing_or_flat_days(self):
        from strength_report import losing_streak
        result=losing_streak({"2024-02-27":-.01,"2024-02-29":-.02,"2024-03-01":-.03,
                              "2024-03-02":0.,"2024-03-03":-.05})
        self.assertEqual(result["length"],2)
        self.assertEqual(result["start"],"2024-02-29")
        self.assertAlmostEqual(result["net"],.98*.97-1)

    def test_confirm_on_close_and_keep_discount(self):
        from daily_wait import wait_for
        prices=[99.,98.,99.2,98.5,98.8,100.]
        self.assertEqual(wait_for(prices,100,"drop",.01),1)
        self.assertEqual(wait_for(prices,100,"turn",.01),5)
        self.assertIsNone(wait_for(prices[:4],100,"turn",.01))
        self.assertEqual(wait_for(prices[:5],100,"turn",.01),5)
        self.assertIsNone(wait_for([100]*120+[90],100,"drop",.01))
        self.assertEqual(wait_for([100]*119+[99],100,"drop",.01),120)

    def test_fill_uses_execution_minute_after_confirmed_signal(self):
        from exits import Order,Exit,MARKETS,simulate
        from market import stamp,utc
        from minute_spot import MINUTE
        prices=[100.]*241
        prices[0]=50.
        prices[5]=93.
        prices[6]=97.
        bars=[(p,p,p,p,1e6,p,1e6/p,5e5) for p in prices]
        t=stamp("2025-01-01")+1185*MINUTE
        order=Order("ETHUSDT",t,50.,1000.,.025)
        rule=Exit("extra",lead=30,entry_wait=5)
        stats,log,_=simulate([(t,[(order,bars)])],Exit("time"),MARKETS[0],overrides={t:rule})
        self.assertEqual(log[0][1],utc(t+6*MINUTE))
        self.assertEqual(log[0][4],97.)
        self.assertEqual(log[0][7],"time")
        self.assertGreater(stats[4],0)
        self.assertLessEqual(log[0][2],utc(t+240*MINUTE))

    def test_invalid_waits_rejected(self):
        from exits import Exit,MARKETS,fill
        for value in (-1,1.5,210):
            with self.assertRaises(ValueError):
                fill([None]*241,100,100,Exit("test",entry_wait=value),MARKETS[0])
