import unittest
from dataclasses import replace

try:
    import numpy as np
except ImportError:
    np=None
else:
    from exits import Order,Exit,MARKETS
    from liquidity import RULES,fill_buy,settle
    from market import STEP
    from spot_archive import ASSETS,DAY
    from technicals import guarded_budget
    from weekly_execution import adapt,quote_lows,transitions
    from weekly_quote_replay import synthetic,first_books,execute_at
    from weekly_retry import top_up
    from weekly_book_pairs import schedule


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class WeeklyExecutionTests(unittest.TestCase):
    def setUp(self):
        self.t=DAY+79*STEP
        self.order=Order("ETHUSDT",self.t,100.,1000.,.0125)
        self.ticks=np.tile([100.,100.,100.,100.,1e5,100.,1e3,5e4],(180,1))
        self.bars=np.tile(self.ticks[0],(241,1))
        self.policy=Exit("extra",lead=30,target=.006)

    def test_synthetic_entry_uses_only_last_complete_second(self):
        self.ticks[12,3]=101.
        self.ticks[13:]=np.nan
        s=synthetic(self.order,self.ticks,13,.0002,75.)
        self.assertAlmostEqual(s.mid,101.)
        self.assertAlmostEqual(s.capacity(),75.)
        self.assertAlmostEqual(fill_buy(s,125.)[1],75.*RULES.costs.buy)
        with self.assertRaises(ValueError):
            synthetic(self.order,self.ticks,14,.0002,75.)
        with self.assertRaises(ValueError):
            synthetic(self.order,self.ticks,0,.0002,75.)

    def test_paper_stop_and_purchase_match_replay(self):
        state={"cash":10000.,"positions":{}}
        s=synthetic(self.order,self.ticks,13,.0002,75.)
        settle(state,{"ETH":s},["ETH"],s.time,staged=True,limits={"ETH":1000.},
               rsi_values={"ETH":50},evening=True,small_evening=True,early=True)
        pos=state["positions"]["ETH"]
        rule,_=adapt(self.policy,MARKETS[0],"both")
        self.assertAlmostEqual(pos["stop"],s.asks[0][0]*(1-rule.stop))
        self.assertAlmostEqual(pos["take"],s.asks[0][0]*(1+self.policy.target))
        audit=[]
        executor=execute_at({(self.order.pair,self.t):self.ticks},
                            {"ETH":(75.,.0002,30.,.0005)},"median",13,audit)
        self.bars[0,6]=0.
        self.bars[0,2]=70.
        _,log,_=executor([(self.t,[(self.order,self.bars)])],self.policy,MARKETS[0],
                         budget=guarded_budget,capital=10000.,record=None)
        self.assertEqual(log[0][7],"time")
        self.assertAlmostEqual(log[0][3],pos["qty"])
        self.assertAlmostEqual(log[0][5],pos["cost"])
        self.assertAlmostEqual(audit[0][5],pos["cost"])

    def test_first_quarter_only_and_no_mutation(self):
        self.bars[:,2]=85.
        observed=quote_lows(self.bars)
        self.assertTrue((observed[:15,2]==100.).all())
        self.assertEqual(observed[15,2],85.)
        self.assertTrue((self.bars[:,2]==85.).all())
        with self.assertRaises(ValueError):
            adapt(self.policy,replace(MARKETS[0],slip=.25),"both")

    def replay_retry(self,case="all",policy=None):
        audit,attempts=[],[]
        executor=execute_at({(self.order.pair,self.t):self.ticks},
                            {"ETH":(75.,.0002,30.,.0005)},"median",13,audit,
                            second_fill=top_up(case,attempts))
        _,log,_=executor([(self.t,[(self.order,self.bars)])],policy or Exit("time",lead=30),
                         MARKETS[0],budget=guarded_budget,capital=10000.,record=None)
        self.assertAlmostEqual(log[0][5],audit[0][5])
        return log[0],attempts

    def test_second_buy_uses_only_remaining_budget_and_last_completed_second(self):
        self.ticks[72,3]=101.
        self.ticks[73:,3]=75.
        trade,attempts=self.replay_retry("others")
        (r,)=attempts
        self.assertAlmostEqual(r[7],101*1.0001)
        self.assertGreater(r[10],r[9])
        self.assertAlmostEqual(trade[5],125.)
        self.assertAlmostEqual(r[4]+r[5],125.)
        self.assertAlmostEqual(trade[3],(r[4]/r[6]+r[5]/r[7])/RULES.costs.buy)
        self.assertEqual(self.replay_retry("ada")[1],[])
        self.assertEqual(self.replay_retry(policy=self.policy)[1],[])

    def test_stopped_trade_cannot_be_topped_up(self):
        self.ticks[72,3]=90.
        self.assertEqual(self.replay_retry()[1],[])
        self.ticks[72,3]=95.
        (_,attempts)=self.replay_retry()
        self.assertEqual(attempts[0][9],attempts[0][10])
        self.bars[0,3]=90.
        trade,attempts=self.replay_retry()
        self.assertEqual(attempts,[])
        self.assertEqual(trade[7],"stop")

    def test_pair_uses_changed_depth_and_distinct_clock(self):
        pairs=[(STEP,STEP+10250,STEP+80700,{"ETH":(75.,.0002)},{"ETH":(20.,.0004)}),
               (0,15000,75000,{"ETH":(60.,.0001)},{"ETH":(35.,.0002)})]
        shift=(-self.t//STEP)%2
        first,second=schedule(pairs,shift)
        self.assertEqual(first(self.t)[0],10)
        self.assertEqual(second(self.t,"ETH"),(80,20.,.0004))
        self.assertEqual(schedule(pairs,shift+1)[1](self.t,"ETH"),(75,35.,.0002))
        self.ticks[79,3]=102.
        attempts=[]
        executor=execute_at({(self.order.pair,self.t):self.ticks},first,"median",None,[],
                            second_fill=top_up("all",attempts,second))
        _,log,_=executor([(self.t,[(self.order,self.bars)])],Exit("time",lead=30),
                         MARKETS[0],budget=guarded_budget,capital=10000.,record=None)
        self.assertAlmostEqual(log[0][5],95.*RULES.costs.buy)
        self.assertAlmostEqual(attempts[0][7],102.*1.0002)
        self.assertTrue(attempts[0][1].endswith(":20"))

    def test_snapshot_delay_is_first_eligible_observation(self):
        rows=[dict(observed_ms=t,asset=a) for t in (STEP+60100,STEP+12100,2*STEP+120001) for a in ASSETS]
        self.assertEqual(first_books(rows),[(STEP,STEP+12100,12.1)])
        with self.assertRaises(ValueError):
            first_books(rows[:-1])
        with self.assertRaises(ValueError):
            first_books(rows+[rows[0]])

    def test_missing_buy_cannot_be_paired_with_another_day(self):
        row=["2022-01-01",1,"ETHUSDT","entry","sale",125.,"time",0.,3.]
        records=list(transitions([row],[["2022-01-02",*row[1:]]]))
        self.assertEqual([x[3:5] for x in records],[["time","absent"],["absent","time"]])
