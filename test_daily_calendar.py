import sqlite3
import unittest
from datetime import date,timedelta
from daily_calendar import MINUTE,observe,resolve,calendar,prepare
from market import STEP
from spot_archive import DAY


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        prepare(self.db)
        self.db.execute("CREATE TABLE paper_equity(account,t)")
        self.db.execute("CREATE TABLE fills(t,asset,side,qty,pnl,reason,account)")
        self.db.executemany("INSERT INTO paper_equity VALUES(16,?)",
                            [(t,) for t in range(DAY,2*DAY+MINUTE,MINUTE)])
        for t in range(DAY,2*DAY,STEP):
            observe(self.db,16,t,{},True)

    def yesterday(self):
        return list(calendar(self.db,16,2*DAY,0))[-2]

    def test_complete_zero_trade_and_missing_inputs(self):
        self.assertEqual(self.yesterday()[2],"no_signal")
        self.db.execute("UPDATE paper_decision SET ready=0 WHERE boundary=?",(DAY,))
        self.assertEqual(self.yesterday()[2],"unknown")
        observe(self.db,16,DAY+5000,{},True)
        self.assertEqual(self.yesterday()[2],"no_signal")
        self.db.execute("DELETE FROM paper_equity WHERE t BETWEEN ? AND ?",(DAY+MINUTE,DAY+3*MINUTE))
        y=self.yesterday()
        self.assertEqual((y[2],y[7],y[9]),("unknown",4.,1))

    def test_midnight_gap_marks_both_dates(self):
        self.db.execute("DELETE FROM paper_equity WHERE t>?",(2*DAY-2*MINUTE,))
        t=2*DAY+2*MINUTE
        self.db.execute("INSERT INTO paper_equity VALUES(16,?)",(t,))
        before,now=list(calendar(self.db,16,t,0))[-2:]
        self.assertEqual((before[9],now[9]),(1,1))
        self.assertEqual(before[2],"unknown")

    def test_skip_replacement_and_late_outcomes(self):
        for offset,status in enumerate(("bought","skipped","late","blocked","replaced")):
            t=DAY+offset*2*STEP
            state=dict(seen=t,due=t+STEP,targets=["BTC"],evening=True)
            observe(self.db,16,t,state,True)
            observe(self.db,16,t+1000,state,True)
            now=t+STEP+(120001 if status=="late" else 0)
            if status=="replaced":
                state=dict(seen=now,due=now+STEP,targets=["ETH"])
                observe(self.db,16,now,state,True)
            resolve(self.db,16,now,state,[("BTC","BUY" if status=="bought" else "SKIP")],status=="blocked")
            row=self.db.execute("SELECT status FROM paper_decision WHERE boundary=?",(t,)).fetchone()
            self.assertEqual(row,(status,))

    def test_open_sale_and_end_of_day(self):
        self.db.execute("INSERT INTO fills VALUES(?,'BTC','BUY',1,NULL,'primary',16)",(DAY+STEP,))
        self.assertEqual(self.yesterday()[2],"open")
        self.db.execute("INSERT INTO fills VALUES(?,'BTC','SELL',1,3,'exit',16)",(DAY+2*STEP,))
        row=list(calendar(self.db,16,DAY+3*STEP,0))[-1]
        self.assertEqual(row[2:4],["settling",None])
        self.assertEqual(self.yesterday()[2:4],["win",3.])

    def test_long_outage_expires_before_new_decision(self):
        state=dict(seen=DAY,due=DAY+STEP,targets=["ETH"])
        observe(self.db,16,DAY,state,True)
        resolve(self.db,16,DAY+3*STEP,state,[],[])
        self.assertEqual(self.yesterday()[2],"late")


try:
    import numpy as np
except ImportError:
    np=None


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class ConsistencyTests(unittest.TestCase):
    def test_loss_days_are_not_dropped_as_winners(self):
        from daily_consistency import concentration
        start=date(2026,1,1)
        days=[(start+timedelta(days=i),True,v,0) for i,v in enumerate((.0003,-.0002,.0001))]
        rates=concentration(days)
        self.assertEqual(rates[5],1)
        self.assertAlmostEqual(rates[2],(1-.0002)**(365.2425/3)-1)
        self.assertEqual(rates[4],rates[2])

    def test_annual_objective_checks_both_risk_and_return(self):
        from daily_windows import summary
        rows=[["normal","original",str(i),"",1,1,0,net,dd,-.01,-.02,.1]
              for i,(net,dd) in enumerate(((.30,.20),(.31,.21),(.29,.19)))]
        self.assertEqual(summary(rows),[3,3,.29,.30,.31,.21,1,0,0])
        with self.assertRaises(ValueError):
            summary(rows+rows)

    def test_partial_weeks_and_multiple_entries(self):
        from daily_consistency import periods,series,summarize
        start=date(2026,1,1)
        monday=start+timedelta(days=4)
        days=list(series([(monday,40.,3.),(monday,40.,-2.)],start,date(2026,2,1)))
        self.assertEqual(len(days),31)
        weeks=list(periods(days,"week"))
        self.assertEqual(len(weeks),3)
        self.assertEqual(weeks[0][2:4],[1,1])
        self.assertAlmostEqual(weeks[0][-1],.0001)
        self.assertEqual(summarize(weeks)[:4],[3,1,0,2])
        self.assertEqual(len(list(periods(days,"month"))),1)
