import unittest
from datetime import date,timedelta

try:
    import numpy as np
except ImportError:
    np=None
else:
    from daily_switch import evaluate
    from exits import Order,Exit,MARKETS
    from market import STEP,stamp
    from spot_archive import DAY
    from trend_starts import HEADER,pair,summarize
    from trend_weeks import rolling,pair as pair_weeks,summary as week_stats


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class StartTests(unittest.TestCase):
    def setUp(self):
        self.left=stamp("2022-01-03")
        self.right=stamp("2023-01-03")
        self.base=dict(start="2022-01-03",end_exclusive="2023-01-03",market="normal",weeks="52",
                       first_buy="2022-01-03 00:16",net=".1",dd=".04",extra_net="-.001",wins="39",gap_count="1")
        self.values=[.12,.05,-.001,.001,.002,20.,20,12,52,52,38,14,1,192.,self.base["first_buy"]]

    def test_compare_identical_starts(self):
        row=pair("normal",self.left,self.right,self.values,self.base)
        self.assertAlmostEqual(row[-2],.02)
        self.assertEqual(row[-1],-1)
        for change in (dict(market="thin"),dict(first_buy="2022-01-04 00:16"),
                       dict(start="2022-01-04"),dict(weeks=51),dict(end_exclusive="2023-01-04")):
            with self.assertRaises(ValueError):
                pair("normal",self.left,self.right,self.values,dict(self.base,**change))
        record=dict(zip(HEADER.split(),row,strict=True))
        self.assertEqual(summarize([record])[-1],0)
        record["win_delta"]=0
        self.assertEqual(summarize([record])[-1],1)
        with self.assertRaises(ValueError):
            summarize([record,record])

    def test_removing_best_days_never_discards_losses(self):
        data={}
        plan=[]
        for d in range(4):
            t=self.left+d*DAY+STEP
            order=Order("BTCUSDT",t,100.,1000.,.01)
            plan.append([(t,[order],Exit("extra",lead=30))])
            data[order.pair,t]=np.tile([100.,100.,100.,100.,1e6,100.,10000.,500000.],(241,1))
        kwargs=dict(right=self.left+4*DAY)
        with_skips,_=evaluate(plan,{},data,MARKETS[0],self.left,
                              allow_extra=lambda t,k,last:last is None,**kwargs)
        direct,_=evaluate(plan[:1],{},data,MARKETS[0],self.left,**kwargs)
        self.assertLess(direct[3],0)
        self.assertEqual(direct[11],direct[3])
        self.assertEqual(direct[11],with_skips[11])
        data["BTCUSDT",plan[1][0][0]][2:,:]=[105.,105.,105.,105.,1e6,105.,10000.,500000.]
        mixed,_=evaluate(plan[:2],{},data,MARKETS[0],self.left,**kwargs)
        self.assertGreater(mixed[3],0)
        self.assertEqual(mixed[11],direct[3])

    def test_idle_rolling_window_is_distinct_from_a_calendar_week(self):
        begin=date(2022,1,2)
        returns=[-.1]+[0]*7+[.05]
        days=[(begin+timedelta(days=i),bool(r),r,0) for i,r in enumerate(returns)]
        windows=list(rolling(days))
        self.assertEqual([x[2] for x in windows],[1,0,1])
        self.assertEqual(week_stats(windows)[:4],[3,1,1,1])
        days[4]=days[3]
        with self.assertRaises(ValueError):
            list(rolling(days))

    def test_weekly_switches_and_compounding(self):
        values=[.1,-.1,0.,0.,0.,0.,0.,.20]
        dates=[date(2023,1,1)+timedelta(days=i) for i in range(len(values))]
        events=list(rolling([(d,bool(r),r,0.) for d,r in zip(dates,values)]))
        self.assertAlmostEqual(events[0][4],-.01)
        self.assertAlmostEqual(events[1][4],.08)
        other=[[*events[0][:4],.01],[*events[1][:4],0.]]
        self.assertEqual([r[-2:] for r in pair_weeks(events,other)],[[1,0],[0,1]])
        with self.assertRaises(ValueError):
            list(pair_weeks(events,other[::-1]))
