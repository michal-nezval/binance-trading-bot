import sqlite3
import unittest

from depth_context import comparisons,summarize
from depth_study import MINUTE,TABLE
from market import STEP,utc
from spot_archive import ASSETS,DAY


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript(TABLE+""";
            CREATE TABLE quotes(asset,t,c);
            CREATE TABLE peer_signals(t,asset,hourly);
            CREATE TABLE flow_signals(t,asset,ratio);""")
        self.start=DAY+20*STEP
        for i in range(5):
            slot=self.start+i*STEP
            for a in ASSETS:
                # ETH ranks worst before the waiting period, SOL afterwards.
                weak=a==("ETH" if i==0 else "SOL")
                self.db.executemany("INSERT INTO quotes VALUES (?,?,?)",
                    [(a,slot-17*STEP,100),(a,slot-STEP,98 if weak else 100)])
                self.db.execute("INSERT INTO peer_signals VALUES (?,?,?)",(slot,a,-.09 if a=="BTC" else 0))
                self.db.execute("INSERT INTO flow_signals VALUES (?,?,?)",(slot,a,2 if i==0 else 1))
                self.db.execute("""INSERT INTO depth_study
                    (slot,asset,horizon,observed,seq,bucket,state,entry,entry_id,finished,exit_id,gain)
                    VALUES (?,?,15,?,1,?,'done',?,2,?,3,?)""",
                    (slot,a,slot,"buyers" if a=="ETH" and i==1 else "mixed",
                     slot+MINUTE,slot+16*MINUTE,.01 if a=="ETH" else -.01))

    def group(self,label):
        return [r for r in comparisons(self.db,self.start+6*STEP) if r[2]==label]

    def test_select_before_wait_measure_pressure_after_wait(self):
        row,=self.group("buyers")
        self.assertEqual(row[:6],[utc(self.start+STEP),15,"buyers","ETH","done",1])
        self.assertEqual(row[6:9],[.01,-.01,.02])
        self.assertEqual(row[13:15],["mixed","buyers"])
        self.assertEqual(self.group("weak")[1][3],"SOL")
        shock,=self.group("shock")
        self.assertEqual(shock[3],"BTC")
        self.assertAlmostEqual(shock[7],-.005)
        self.assertEqual(shock[12],2)

    def test_skip_missing_prior_and_never_look_ahead(self):
        early=[r for r in comparisons(self.db,self.start+STEP) if r[2]=="buyers"]
        self.assertEqual(len(early),1)
        self.assertEqual(early[0][4],"pending")
        self.assertIsNone(early[0][6])
        self.assertEqual(early[0][-2:],[None,None])
        self.db.execute("DELETE FROM depth_study WHERE slot=? AND asset='LINK'",(self.start,))
        self.assertFalse(self.group("buyers"))
        self.assertFalse(self.group("shock"))
        self.assertEqual(self.group("weak")[0][0],utc(self.start+2*STEP))

    def test_reserve_even_if_exit_failed(self):
        self.db.execute("UPDATE depth_study SET state='no_sale' WHERE asset='ADA' AND slot=?",
                        (self.start+STEP,))
        weak=self.group("weak")
        self.assertEqual([r[5] for r in weak],[1,0,1,0])
        self.assertIsNone(weak[0][6])
        stats=next(r for r in summarize(weak) if r[1]=="weak" and r[0]==15)
        self.assertEqual(stats[2:6],[1,0,1,0])
        self.assertEqual(self.group("market")[0][4],"done")

    def test_require_matched_clocks_and_no_open_profit(self):
        for change,status in (("finished=finished+1","missing"),("entry_id=1","missing"),
                              ("state='open'","pending")):
            self.db.execute("UPDATE depth_study SET "+change+" WHERE asset='ADA' AND slot=?",
                            (self.start+STEP,))
            row,=self.group("buyers")
            self.assertEqual(row[4],status)
            self.assertEqual(row[6:9],[None]*3)
            self.db.execute("UPDATE depth_study SET finished=slot+960000,entry_id=2,state='done'")
