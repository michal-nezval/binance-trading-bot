import sqlite3
import unittest
from unittest.mock import patch

import liquidity
import regime
from test_liquidity import quote
from market import STEP
from spot_archive import DAY


class RegimeTests(unittest.TestCase):
    def test_turnover_uses_previous_eight_days_in_quote_currency(self):
        day=40*DAY
        rows=[[day+(i-8)*DAY,1,1,1,1,123,day+(i-7)*DAY-1,str(i+1)] for i in range(8)]
        with patch("market.get",return_value=rows) as get:
            self.assertEqual(regime.daily_turnover("BTC",day),list(range(1,9)))
            self.assertEqual(get.call_args.kwargs["endTime"],day-1)
            rows[-1][6]+=1
            with self.assertRaises(ValueError):
                regime.daily_turnover("BTC",day)

    def test_confirmation_cache_resets_at_midnight_and_rejects_tie(self):
        db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        trend=regime.Regime(.08,.14,("ETH","BTC"))
        with patch("regime.daily_turnover",side_effect=[[1]*8,[1]*7+[2],[3]*8,[3]*8]) as fetch:
            first,ratio=regime.confirmed(db,40*DAY,trend)
            self.assertEqual(first.leaders,("BTC",))
            self.assertEqual(ratio,{"ETH":1.,"BTC":2.})
            self.assertEqual(regime.confirmed(db,41*DAY-1,trend)[0],first)
            self.assertEqual(fetch.call_count,2)
            self.assertFalse(regime.confirmed(db,41*DAY,trend)[0].leaders)
            self.assertEqual(trend.leaders,("ETH","BTC"))

    def test_strict_boundaries_and_ranking(self):
        prices={"BTC":(110,100),"ETH":(115,100),"SOL":(105,100)}
        self.assertFalse(regime.classify((105,100,90),prices).leaders)
        self.assertFalse(regime.classify((110,100,100),prices).leaders)
        self.assertEqual(regime.classify((111,100,100),prices).leaders,("ETH","BTC"))
        self.assertEqual(regime.classify((111,100,100),{"A":(2,1),"B":(1,1)}).leaders,("A",))
        with self.assertRaises(ValueError):
            regime.classify((111,100,0),prices)

    def test_frozen_inputs_and_day_boundary(self):
        db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        prices=[100]*30+[112]
        with patch("regime.daily_closes",return_value=prices) as fetch:
            first=regime.today(db,40*DAY)
            self.assertTrue(first.rising)
            prices[-1]=90
            self.assertEqual(regime.today(db,41*DAY-1),first)
            self.assertFalse(regime.today(db,41*DAY).rising)
            self.assertEqual(fetch.call_count,16)

    def test_daily_candles_are_closed(self):
        rows=[[i*DAY,1,1,1,1,5,(i+1)*DAY-1] for i in range(31)]
        with patch("market.get",return_value=rows) as get:
            self.assertEqual(len(regime.daily_closes("BTC",31*DAY)),31)
            self.assertEqual(get.call_args.kwargs["endTime"],31*DAY-1)
            rows[-1][-1]+=1
            with self.assertRaises(ValueError):
                regime.daily_closes("BTC",31*DAY)


class SwitchTests(unittest.TestCase):
    def setUp(self):
        db=self.db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE liquidity(id INTEGER PRIMARY KEY,state TEXT)")
        db.execute("CREATE TABLE quotes(asset TEXT,l REAL,t INTEGER)")
        db.execute("CREATE TABLE fills(t,asset,side,qty,value,pnl,reason,depth,account)")
        self.trend=regime.Regime(.08,.14,("BTC",))
        self.base=regime.Regime(-.05,-.10,())

    def step(self,when,mode,limit=500,account=5,signal=False,indicators=None):
        s=quote(when)
        s.reserve=limit
        if signal:
            s.ratio=5
            s.due=when+STEP
        with self.db,patch("liquidity.ASSETS",("BTC",)):
            return liquidity.account_step(self.db,{"BTC":s},when+1000,account,{},mode,indicators)

    def test_rsi_is_frozen_at_signal_and_missing_input_cannot_arm(self):
        self.step(DAY-2*STEP,self.base,account=7)
        first=self.step(DAY,self.base,account=7,signal=True)
        self.assertNotIn("targets",first)
        self.step(DAY+STEP,self.base,account=7,signal=True,limit=5000,indicators={"BTC":40})
        state=self.step(DAY+2*STEP,self.base,account=7,limit=5000,indicators={"BTC":10})
        self.assertAlmostEqual(state["positions"]["BTC"]["cost"],1000)
        self.assertEqual(state["rsi"]["BTC"],40)

    def test_accounts_cut_size_after_observed_stop(self):
        for account in (7,8,9,10):
            self.step(DAY-2*STEP,self.base,account=account)
            self.step(DAY,self.trend,account=account,indicators={"BTC":65})
            state=self.step(DAY+STEP,self.trend,limit=5000,account=account)
            self.assertAlmostEqual(state["positions"]["BTC"]["cost"],2000.)
        self.db.execute("INSERT INTO quotes VALUES('BTC',85,?)",(DAY+2*STEP,))
        for account in (7,8,9,10):
            state=self.step(DAY+3*STEP,self.trend,account=account)
            self.assertFalse(state["positions"])
            self.assertEqual(state.get("stop_days"),{"BTC":1} if account>=8 else None)
            self.step(2*DAY,self.trend,account=account,indicators={"BTC":65})
            again=self.step(2*DAY+STEP,self.trend,limit=5000,account=account)
            self.assertAlmostEqual(again["positions"]["BTC"]["cost"],
                                   state["cash"]*(.1 if account>=8 else .2))
        reasons=self.db.execute("SELECT account FROM fills WHERE reason LIKE '%poloviční%'").fetchall()
        self.assertEqual(reasons,[(8,),(9,),(10,)])

    def test_early_account_only_diverges_on_reversal_exit(self):
        amounts=[]
        for k in (9,10):
            self.step(DAY-2*STEP,self.base,account=k)
            self.step(DAY,self.base,account=k,signal=True,indicators={"BTC":24})
            state=self.step(DAY+STEP,self.base,account=k)
            pos=state["positions"]["BTC"]
            amounts.append((pos["cost"],pos["qty"],pos["deadline"]))
            state=self.step(pos["deadline"]-2*STEP,self.base,account=k)
            self.assertEqual(state["positions"]["BTC"].get("steps"),4 if k==10 else None)
            self.assertFalse(self.step(pos["deadline"],self.base,account=k)["positions"])
        self.assertEqual(amounts[0],amounts[1])

    def test_strict_account_keeps_reversal_when_growth_unconfirmed(self):
        weak=regime.Regime(.08,.14,("BTC",),("BTC",),.95,1.3)
        self.step(DAY-2*STEP,self.base,account=11)
        state=self.step(DAY,weak,account=11,indicators={"BTC":62})
        self.assertNotIn("targets",state)
        self.step(DAY+STEP,weak,account=11,indicators={"BTC":22},signal=True)
        state=self.step(DAY+2*STEP,weak,account=11)
        pos=state["positions"]["BTC"]
        self.assertTrue(pos["early"])
        self.assertFalse(pos.get("trend"))
        self.assertEqual(pos["deadline"],DAY+18*STEP)

    def test_strict_account_allows_confirmed_trend_only_once(self):
        strong=regime.Regime(.08,.14,("BTC",),("BTC",),1.2,1.3)
        self.step(DAY-2*STEP,self.base,account=11)
        state=self.step(DAY,strong,account=11,indicators={"BTC":66})
        self.assertEqual(state["recent"],["BTC"])
        state=self.step(DAY+STEP,strong,account=11)
        self.assertTrue(state["positions"]["BTC"]["trend"])
        self.assertEqual(state["positions"]["BTC"]["deadline"],2*DAY-STEP)

    def test_focus_freezes_two_day_ranking_and_honors_capacity(self):
        def step(t,mode):
            books={k:quote(t) for k in ("BTC","ETH")}
            for a,s in books.items():
                s.asset=a
                s.reserve=50000
                s.volume=30_000_000
                s.bids=[(99.99,1000)]
                s.asks=[(100,1000)]
            with self.db,patch("liquidity.ASSETS",("BTC","ETH")):
                return liquidity.account_step(self.db,books,t+1000,9,{},mode,{"BTC":65,"ETH":62})
        step(DAY-2*STEP,self.base)
        step(DAY,regime.Regime(.08,.14,("BTC","ETH"),("ETH","SOL")))
        state=step(DAY+STEP,regime.Regime(.08,.14,("BTC","ETH"),("BTC","SOL")))
        self.assertAlmostEqual(state["positions"]["ETH"]["cost"],3000.)
        self.assertAlmostEqual(state["positions"]["BTC"]["cost"],1000.)
        self.assertAlmostEqual(state["cash"],6000.)

    def test_trend_can_buy_only_once_and_unwinds_by_midnight(self):
        self.step(DAY-2*STEP,self.base)
        self.step(DAY,self.trend)
        state=self.step(DAY+STEP,self.trend,limit=100)
        pos=state["positions"]["BTC"]
        self.assertAlmostEqual(pos["cost"],100*liquidity.RULES.costs.buy)
        self.assertEqual(pos["deadline"],2*DAY-STEP)
        self.assertFalse(self.step(2*DAY-4*STEP,self.trend)["positions"]["BTC"].get("steps"))
        self.assertEqual(self.step(2*DAY-3*STEP,self.trend)["positions"]["BTC"]["steps"],4)
        self.assertFalse(self.step(2*DAY-STEP,self.trend)["positions"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM fills WHERE side='BUY'").fetchone()[0],1)

    def test_downtrend_uses_normal_exit_and_missed_entry_not_replayed(self):
        self.step(DAY-2*STEP,self.base)
        self.assertFalse(self.step(DAY+STEP,self.trend)["positions"])
        self.step(2*DAY+STEP,self.base,signal=True)
        pos=self.step(2*DAY+2*STEP,self.base)["positions"]["BTC"]
        self.assertEqual(pos["deadline"],2*DAY+18*STEP)
        self.assertFalse(pos.get("trend"))

    def test_no_trend_inputs_no_new_decisions(self):
        self.step(DAY-2*STEP,self.base)
        state=self.step(DAY,None,signal=True)
        self.assertNotIn("targets",state)
        self.assertFalse(self.step(DAY+STEP,self.base)["positions"])

    def test_confirmation_has_separate_cash_and_reversal_fallback(self):
        for account,mode in ((5,self.trend),(6,self.base)):
            self.step(DAY-2*STEP,self.base,account=account)
            self.step(DAY,mode,account=account)
        ordinary=self.step(DAY+STEP,self.trend,account=5)
        filtered=self.step(DAY+STEP,self.base,account=6,signal=True)
        self.assertTrue(ordinary["positions"]["BTC"]["trend"])
        self.assertFalse(filtered["positions"])
        self.assertGreater(filtered["cash"],ordinary["cash"])
        pos=self.step(DAY+2*STEP,self.base,account=6)["positions"]["BTC"]
        self.assertFalse(pos.get("trend"))

    def test_confirmation_unavailable_does_not_create_new_signal(self):
        self.step(DAY-2*STEP,self.base,account=6)
        state=self.step(DAY,None,account=6,signal=True)
        self.assertNotIn("targets",state)
        self.assertFalse(self.step(DAY+STEP,self.trend,account=6)["positions"])
