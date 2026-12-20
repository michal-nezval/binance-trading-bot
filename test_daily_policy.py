import json
import sqlite3
import unittest

from daily_policy import EVENING,TAKE,SYMBOLS,closed_days,laggard,describe,features,paired_exits
from liquidity import account_step,turnover_reserve,RULES
from market import STEP
from regime import Regime
from spot_archive import DAY,ASSETS
from test_liquidity import quote

try:
    import numpy as np
except ImportError:
    np=None


class DailyPaperTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("CREATE TABLE liquidity(id INTEGER PRIMARY KEY,state TEXT)")
        self.db.execute("CREATE TABLE quotes(asset TEXT,l REAL,t INTEGER,c REAL)")
        self.db.execute("CREATE TABLE fills(t,asset,side,qty,value,pnl,reason,depth,account)")
        self.t=DAY+EVENING
        for symbol,end in zip(SYMBOLS,[105,90,95,101],strict=True):
            for i,close in [(17,100),(1,end),(0,1 if symbol=="ETH" else 200)]:
                self.db.execute("INSERT INTO quotes VALUES(?,?,?,?)",(symbol,close,self.t-i*STEP,close))
        self.step(self.t-2*STEP)

    def step(self,t,bid=99.99,drop=False,account=13,depth=200,reserve=5000,regime=None):
        books={}
        for name in ASSETS:
            s=quote(t)
            s.asset=name
            s.time=t+1000
            s.reserve=reserve
            s.bids=[(bid,depth)]
            s.asks=[(bid+.01,depth)]
            if drop and name=="BTC":
                s.due=t+STEP
                s.ratio=5
            books[name]=s
        return account_step(self.db,books,t+1000,account,{},regime or Regime(-.02,-.15,()),dict.fromkeys(ASSETS,50))

    def test_evening_includes_signal_volume_but_excludes_waiting_quarter(self):
        amounts=[10000]*24+[20000]*72+[50000]
        self.assertAlmostEqual(turnover_reserve(amounts),175.)
        amounts[-1]=0
        self.assertAlmostEqual(turnover_reserve(amounts),175.)
        with self.assertRaises(ValueError):
            turnover_reserve(amounts[:-1])
        for account in (13,14,15,16,17,18,19):
            if account!=13:  # initialized in setUp
                self.step(self.t-2*STEP,account=account)
            self.step(self.t,account=account,reserve=40)
            state=self.step(self.t+STEP,account=account,reserve=90)
            self.assertAlmostEqual(state["positions"]["SOL"]["cost"],90*RULES.costs.buy)

    def test_weekly_fallback_counts_fills_only_and_keeps_small_budget(self):
        self.step(self.t-2*STEP,account=18)
        for k,side in ((18,"SKIP"),(16,"BUY")):
            self.db.execute("INSERT INTO fills VALUES(?,?,?,?,?,?,?,?,?)",
                            (self.t-DAY,"ETH",side,int(side=="BUY"),100,0,"","",k))
        self.step(self.t,account=18)
        state=self.step(self.t+STEP,account=18)
        self.assertAlmostEqual(state["positions"]["SOL"]["cost"],125.)
        self.assertFalse(state["positions"]["SOL"].get("quick_profit"))

    def test_weekly_recent_fill_blocks_only_evening(self):
        self.step(self.t-2*STEP,account=18)
        self.db.execute("INSERT INTO fills VALUES(?,?,?,?,?,?,?,?,?)",
                        (self.t-DAY,"ETH","BUY",1,100,0,"","",18))
        self.assertNotIn("due",self.step(self.t,account=18))
        self.step(self.t+STEP,account=18,drop=True)
        state=self.step(self.t+2*STEP,account=18)
        self.assertIn("BTC",state["positions"])

    def test_six_day_reserve_uses_own_history(self):
        for account in (18,19):
            self.step(self.t-2*STEP,account=account)
            self.db.execute("INSERT INTO fills VALUES(?,?,?,?,?,?,?,?,?)",
                            (self.t-6*DAY,"ETH","BUY",1,100,0,"","",account))
        self.assertNotIn("due",self.step(self.t,account=18))
        self.assertEqual(self.step(self.t,account=19)["due"],self.t+STEP)
        state=self.step(self.t+STEP,account=19)
        self.assertAlmostEqual(state["positions"]["SOL"]["cost"],125.)
        from weekly_policy import next_day
        self.assertEqual(next_day(self.db,18),self.t//DAY+1)
        self.assertEqual(next_day(self.db,19),self.t//DAY+6)

    def midnight_setup(self):
        t=2*DAY
        self.step(self.t-STEP,account=20)
        self.assertNotIn("due",self.step(self.t,account=20))
        self.db.execute("UPDATE quotes SET t=t+?",(t-self.t,))
        self.assertIsNone(laggard(self.db,t))
        self.assertEqual(laggard(self.db,t,account=20),"SOL")
        return t

    def test_midnight_position_closes_same_day_and_has_separate_ledger(self):
        t=self.midnight_setup()
        self.assertEqual(self.step(t,account=20)["due"],t+STEP)
        pos=self.step(t+STEP,account=20)["positions"]["SOL"]
        self.assertAlmostEqual(pos["cost"],125.)
        self.assertAlmostEqual(pos["take"],100*(1+TAKE))
        self.assertEqual(pos["deadline"],t+DAY-STEP)
        self.assertAlmostEqual(self.step(t+32*STEP,account=20)["positions"]["SOL"]["cost"],125.)
        for i in range(5):
            state=self.step(t+DAY-3*STEP+i*60000,account=20)
        self.assertFalse(state["positions"])
        row,=closed_days(self.db,20)
        self.assertEqual(row[1],"midnight")
        self.assertEqual(row[4],0.)
        self.assertAlmostEqual(row[5],state["cash"]-10000.)
        self.assertEqual(self.db.execute("SELECT kind,status FROM paper_decision WHERE account=20 AND due IS NOT NULL").fetchone(),
                         ("midnight","bought"))
        self.db.execute("UPDATE quotes SET t=t+?",(DAY,))
        self.assertNotEqual(self.step(t+DAY,account=20).get("due"),t+DAY+STEP)

    def test_midnight_primary_wins_tie_and_uses_ordinary_deadline(self):
        t=self.midnight_setup()
        self.step(t,account=20,drop=True)
        pos=self.step(t+STEP,account=20)["positions"]["BTC"]
        self.assertNotIn("take",pos)
        self.assertEqual(pos["deadline"],t+(1+RULES.hold)*STEP)

    def start_trend(self):
        from weekly_policy import last_purchase
        t=self.midnight_setup()
        fast=Regime(.08,.09,(),(),1.25,.95,"ETH")
        self.step(t-2*STEP,account=21)
        self.assertEqual(self.step(t,account=21,regime=fast)["targets"],["SOL"])
        self.step(t+STEP,account=21,regime=fast)
        for i in range(5):
            self.step(t+2*STEP+i*60000,bid=101.,account=21)
        state=self.step(t+DAY,account=21,regime=fast)
        self.assertEqual(state["targets"],["ETH"])
        pos=self.step(t+DAY+STEP,account=21,regime=fast)["positions"]["ETH"]
        self.assertAlmostEqual(pos["take"],102.4)
        self.assertAlmostEqual(pos["cost"],state["cash"]*.0125)
        self.assertEqual(last_purchase(self.db,21),t//DAY)
        self.assertEqual(self.db.execute("SELECT kind,status FROM paper_decision WHERE account=21 "
                          "AND boundary=?",(t+DAY,)).fetchone(),("extension","bought"))
        return t+DAY,fast

    def test_extension_own_stop_and_seven_day_gate(self):
        t,fast=self.start_trend()
        state=self.step(t+2*STEP,bid=90.,account=21)
        self.assertNotIn("ETH",state["stop_days"])
        self.assertEqual(state["extension_stops"]["ETH"],t//DAY)
        row=closed_days(self.db,21)[-1]
        self.assertEqual(row[1],"extension")
        self.assertLess(row[6],0)
        self.assertEqual(row[2],row[6])
        self.assertEqual(row[4:6],[0.,0.])
        self.assertNotEqual(self.step(t+DAY,account=21,regime=fast)["due"],t+DAY+STEP)
        self.db.execute("UPDATE quotes SET t=t+?",(6*DAY,))
        self.assertEqual(self.step(t+5*DAY,account=21,regime=fast)["targets"],["SOL"])
        self.step(t+5*DAY+STEP,account=21)
        self.step(t+5*DAY+2*STEP,bid=90.,account=21)
        self.assertNotEqual(self.step(t+7*DAY,account=21,regime=fast)["due"],t+7*DAY+STEP)
        self.assertEqual(self.step(t+8*DAY,account=21,regime=fast)["due"],t+8*DAY+STEP)

    def test_extension_releases_for_primary_and_books_each_leg(self):
        t,fast=self.start_trend()
        for i in range(5):
            self.step(t+3*STEP+i*60000,drop=i==0,account=21,regime=fast)
        pos=self.step(t+4*STEP,account=21)["positions"]["BTC"]
        self.assertNotIn("extension",pos)
        self.assertNotIn("take",pos)
        state=self.step(t+5*STEP,account=21,bid=90.)
        self.assertEqual(state["stop_days"]["BTC"],t//DAY)
        row=closed_days(self.db,21)[-1]
        self.assertEqual(row[1],"base+extension")
        self.assertEqual(row[5],0.)
        self.assertAlmostEqual(row[4]+row[6],row[2])

    def test_midnight_releases_cash_for_later_signal(self):
        t=self.midnight_setup()
        self.step(t,account=20)
        self.step(t+STEP,account=20)
        for i in range(5):
            state=self.step(t+32*STEP+i*60000,drop=i==0,account=20)
        self.assertFalse(state["positions"])
        self.assertIn("BTC",self.step(t+33*STEP,account=20)["positions"])

    def test_reversal_keeps_limit_from_before_the_shock(self):
        self.step(self.t-2*STEP,account=16)
        self.step(self.t,account=16,reserve=40,drop=True)
        state=self.step(self.t+STEP,account=16,reserve=90)
        self.assertAlmostEqual(state["positions"]["BTC"]["cost"],40*RULES.costs.buy)

    def test_budget_audit_matches_first_purchase_and_ignores_retry(self):
        account=15
        self.step(self.t-2*STEP,account=account)
        self.step(self.t,account=account,drop=True)
        self.step(self.t+STEP,account=account,depth=10)
        self.step(self.t+STEP+60000,account=account)
        row,=self.db.execute("SELECT kind,requested,paid,factor FROM paper_entry_budget WHERE account=15")
        first,second=self.db.execute("SELECT value FROM fills WHERE account=15 AND side='BUY' ORDER BY t")
        self.assertEqual(row,("Odraz",1000.,first[0],"Hloubka"))
        self.assertGreater(second[0],0.)

    def test_unfilled_evening_has_zero_budget_ledger_entry(self):
        self.step(self.t)
        self.step(self.t+STEP,reserve=5)
        row,=self.db.execute("SELECT kind,requested,executable,paid,factor FROM paper_entry_budget")
        self.assertEqual(row,("Večer",250.,0.,0.,"Pod minimem"))

    def test_guarded_sale_keeps_the_same_purchase(self):
        for k in (16,17):
            self.step(self.t-2*STEP,account=k)
            self.step(self.t,account=k)
            pos=self.step(self.t+STEP,account=k)["positions"]["SOL"]
            self.assertAlmostEqual(pos["cost"],125.)
            self.assertAlmostEqual(pos["take"],100*(1+TAKE))
            self.assertEqual(bool(pos.get("quick_profit")),k==17)
            after=self.step(self.t+STEP+60000,101,account=k)
            self.assertEqual(bool(after["positions"]),k==16)
        row,=closed_days(self.db,17)
        self.assertAlmostEqual(row[2],after["cash"]-10000.)
        self.assertEqual(row[1],"evening")
        self.assertEqual(self.db.execute("SELECT reason FROM fills WHERE account=17 AND side='SELL'").fetchone(),
                         ("Výběr zisku najednou",))
        self.assertEqual(list(paired_exits(self.db)),[])
        for i in range(2,6):
            final=self.step(self.t+STEP+i*60000,100,account=16)
        p,=paired_exits(self.db)
        self.assertEqual(p[4:7],[5,1,1])
        self.assertAlmostEqual(p[9],10000*(after["cash"]-final["cash"])/125)
        self.db.execute("UPDATE fills SET t=t+1 WHERE account=17 AND side='BUY'")
        self.assertEqual(list(paired_exits(self.db)),[])

    def test_guarded_sale_cannot_restart_after_thin_book(self):
        self.step(self.t-2*STEP,account=17)
        self.step(self.t,account=17)
        pos=self.step(self.t+STEP,account=17)["positions"]["SOL"]
        for i in range(1,5):
            st=self.step(self.t+STEP+i*60000,101,account=17,depth=5 if i==1 else 200)
            self.assertAlmostEqual(st["positions"]["SOL"]["qty"],pos["qty"]*(5-i)/5)
        self.assertFalse(self.step(self.t+STEP+300000,101,account=17)["positions"])

    def test_locked_choice_and_five_sales(self):
        self.assertEqual(laggard(self.db,self.t),"SOL")
        self.assertEqual(self.step(self.t)["targets"],["SOL"])
        state=self.step(self.t+STEP)
        pos=state["positions"]["SOL"]
        self.assertAlmostEqual(pos["cost"],250)
        self.assertAlmostEqual(pos["take"],100*(1+TAKE))
        self.assertEqual(pos["deadline"],2*DAY-STEP)
        for i in range(1,6):
            self.assertEqual(closed_days(self.db),[])
            state=self.step(self.t+STEP+i*60000,101)
        self.assertFalse(state["positions"])
        result,=closed_days(self.db)
        self.assertEqual(result[1],"evening")
        self.assertAlmostEqual(result[2],state["cash"]-10000)
        self.assertGreater(result[2],0)
        self.assertFalse(self.step(self.t+2*STEP,drop=True)["positions"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM fills WHERE side='BUY'").fetchone()[0],1)

    def test_stop_overrides_incomplete_profit_exit(self):
        self.step(self.t)
        self.step(self.t+STEP)
        self.step(self.t+STEP+60000,101)
        state=self.step(self.t+STEP+120000,85)
        self.assertFalse(state["positions"])
        self.assertLess(closed_days(self.db)[0][2],0)
        self.assertEqual(state["stop_days"],{"SOL":1})

    def test_missing_prices_no_choice(self):
        self.db.execute("DELETE FROM quotes WHERE asset='ETH'")
        self.assertIsNone(laggard(self.db,self.t))
        self.assertNotIn("targets",self.step(self.t))

    def test_signal_priority_and_no_replay_after_gap(self):
        self.assertEqual(self.step(self.t,drop=True)["targets"],["BTC"])
        self.assertFalse(self.step(self.t+STEP+180000)["positions"])
        self.assertFalse(self.step(self.t+STEP+240000)["positions"])

    def test_no_evening_entry_on_original_account(self):
        self.step(self.t-2*STEP,account=11)
        self.assertNotIn("targets",self.step(self.t,account=11))

    def priority(self,t,bid=99.99,drop=False):
        return self.step(t,bid,drop,14)

    def test_priority_replaces_evening_and_day_counts_once(self):
        self.priority(self.t-2*STEP)
        self.priority(self.t)
        self.assertIn("SOL",self.priority(self.t+STEP)["positions"])
        change=self.t+2*STEP
        state=self.priority(change,drop=True)
        self.assertEqual(state["targets"],["BTC"])
        self.assertTrue(state["positions"]["SOL"]["switch"])
        for i in range(1,5):
            state=self.priority(change+i*60000)
        self.assertFalse(state["positions"])
        self.assertEqual(closed_days(self.db,14,settled_before="1970-01-02"),[])
        self.assertIn("BTC",self.priority(change+STEP)["positions"])
        self.assertEqual(closed_days(self.db,14),[])
        state=self.priority(change+STEP+60000,85)
        self.assertFalse(state["positions"])
        result,=closed_days(self.db,14,settled_before="1970-01-03")
        self.assertEqual(result[1],"both")
        self.assertAlmostEqual(result[2],result[4]+result[5])
        self.assertAlmostEqual(result[2],state["cash"]-10000)
        self.assertFalse(self.priority(change+2*STEP,drop=True)["positions"])
        self.assertFalse(self.priority(change+3*STEP)["positions"])

    def test_small_evening_account_on_same_book_and_early_exit(self):
        for account,expected in ((14,250),(16,125)):
            self.step(self.t-2*STEP,account=account)
            self.step(self.t,account=account)
            state=self.step(self.t+STEP,account=account)
            self.assertAlmostEqual(state["positions"]["SOL"]["cost"],expected)
            change=self.t+2*STEP
            state=self.step(change,drop=True,account=account)
            self.assertTrue(state["positions"]["SOL"]["switch"])
            for i in range(1,5):
                state=self.step(change+i*60000,account=account)
            balance=state["cash"]
            state=self.step(change+STEP,account=account)
            self.assertAlmostEqual(state["positions"]["BTC"]["cost"],balance*.1)
            state=self.step(change+STEP+60000,85,account=account)
            result,=closed_days(self.db,account,settled_before="1970-01-03")
            self.assertEqual(result[1],"both")
            self.assertAlmostEqual(result[2],result[4]+result[5])
            self.assertAlmostEqual(result[2],state["cash"]-10000)

    def test_small_evening_after_stop_never_halves_twice(self):
        state=self.step(self.t-2*STEP,account=16)
        state["stop_days"]={"SOL":0}
        self.db.execute("UPDATE liquidity SET state=? WHERE id=16",(json.dumps(state),))
        self.step(self.t,account=16)
        state=self.step(self.t+STEP,account=16)
        self.assertAlmostEqual(state["positions"]["SOL"]["cost"],125)
        self.assertNotIn("retry",state["positions"]["SOL"])

    def test_priority_previous_sale_must_settle_before_buy(self):
        self.priority(self.t-2*STEP)
        self.priority(self.t)
        self.priority(self.t+STEP)
        self.priority(self.t+2*STEP,drop=True)
        state=self.priority(self.t+3*STEP)
        self.assertFalse(state["positions"])
        self.assertEqual(self.db.execute("SELECT side FROM fills WHERE account=14 ORDER BY rowid DESC LIMIT 1").fetchone(),("SKIP",))
        self.assertFalse(self.priority(self.t+3*STEP+60000)["positions"])

    def test_priority_cancels_pending_evening_if_signal_on_entry(self):
        self.priority(self.t-2*STEP)
        self.priority(self.t)
        self.assertFalse(self.priority(self.t+STEP,drop=True)["positions"])
        self.assertEqual(list(self.priority(self.t+2*STEP)["positions"]),["BTC"])

    def test_daily_retry_only_on_primary_and_reconciles_total_quantity(self):
        for account in (14,15):
            self.step(self.t-2*STEP,account=account)
            self.step(self.t,drop=True,account=account)
            start=self.t+STEP
            first=self.step(start,account=account,depth=10)["positions"]["BTC"]
            self.assertEqual("retry" in first,account==15)
            second=self.step(start+60000,account=account)["positions"]["BTC"]
            self.assertEqual(second["qty"]>first["qty"],account==15)
            self.assertNotIn("retry",second)
            self.assertFalse(closed_days(self.db,account))
            state=self.step(start+120000,85,account=account)
            self.assertFalse(state["positions"])
            row,=closed_days(self.db,account)
            self.assertEqual(row[1],"base")
            self.assertAlmostEqual(row[2],state["cash"]-10000)
            self.assertEqual(row[2],row[4])

    def test_evening_not_retried_and_secondary_day_still_has_priority(self):
        self.step(self.t-2*STEP,account=15)
        self.step(self.t,account=15)
        first=self.step(self.t+STEP,account=15,depth=10)["positions"]["SOL"]
        self.assertNotIn("retry",first)
        second=self.step(self.t+STEP+60000,account=15)["positions"]["SOL"]
        self.assertEqual(first["qty"],second["qty"])
        state=self.step(self.t+2*STEP,drop=True,account=15)
        self.assertTrue(state["positions"]["SOL"]["switch"])
        self.assertEqual(state["targets"],["BTC"])

    def test_multi_asset_day_is_counted_once(self):
        events=[("BTC","BUY",2,None),("ETH","BUY",3,None),("BTC","SELL",2,3)]
        for a,s,q,p in events:
            self.db.execute("INSERT INTO fills VALUES(?,?,?,?,0,?,'test',NULL,13)",(self.t,a,s,q,p))
        self.assertEqual(closed_days(self.db),[])
        self.db.execute("INSERT INTO fills VALUES(?,'ETH','SELL',3,0,-1,'test',NULL,13)",(self.t+STEP,))
        self.assertEqual(closed_days(self.db)[0][1:3],["base",2])


@unittest.skipIf(np is None,"Walk-forward research uses NumPy")
class DailyFitTests(unittest.TestCase):
    def test_round_trip_costs_with_unchanged_prices(self):
        from daily_target import attribution
        from exits import MARKETS
        from engine import Costs
        c=Costs()
        buy,sell=100*c.buy,100*c.sell
        t=["ETHUSDT","","",1,100,buy,sell,"time",0,sell-buy]
        result=attribution([t],MARKETS[0])
        for value,expected in zip(result,[1,100,0,.2,.1,-.3,0],strict=True):
            self.assertAlmostEqual(value,expected)
        t[-1]=0.
        with self.assertRaises(ValueError):
            attribution([t],MARKETS[0])

    def test_yesterday_only(self):
        from daily_fit import train
        x=features(dict.fromkeys((*SYMBOLS,"BTC"),describe([100.]*97,1.,.51)),"ETH",16)
        rows=[(DAY,x,.001)]*4000+[(2*DAY,x,.08)]*4000
        fitted,n=train(rows,2*DAY)
        self.assertEqual(n,4000)
        self.assertAlmostEqual(fitted.score(x),.001)
        with self.assertRaises(ValueError):
            fitted.choose(DAY,{})

    def test_decision_cannot_see_waiting_or_future_candles(self):
        from daily_fit import observation
        a=np.full((6,8,121),100.)
        a[5]=50
        expected=observation(a,100)
        a[:,:,100:]=np.nan
        self.assertEqual(observation(a,100),expected)
