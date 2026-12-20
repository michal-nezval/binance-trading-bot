import sqlite3
import tempfile
import unittest
from pathlib import Path

from depth_study import MINUTE,report,signal,update
from depth_pairs import compare
from depth_audit import check,BUY,SELL
from spot_archive import ASSETS
from liquidity import FEE,BUFFER
from market import STEP
from spot_archive import DAY
from test_liquidity import quote


class StudyTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.start=DAY+STEP+10000

    def step(self,minutes,seq,*,price=99.99,amount=200,volume=3_000_000):
        s=quote(seq)
        s.time=self.start+int(minutes*MINUTE)
        s.bids=[(price,amount)]
        s.asks=[(price+.01,100)]
        s.volume=volume
        s.taker=.6*volume
        return update(self.db,{"BTC":s},s.time)

    def record(self,h=15):
        return self.db.execute("SELECT state,entry,paid,finished,gain,bucket FROM depth_study "
                               "WHERE slot=? AND horizon=?",(self.start//STEP*STEP,h)).fetchone()

    def test_independent_lagged_observations(self):
        self.assertTrue(self.step(0,1))
        self.assertFalse(self.step(.3,2))
        self.assertFalse(self.step(.5,1))
        self.assertEqual(self.record()[0],"watch")
        self.assertTrue(self.step(1,3,amount=50))
        self.assertEqual(self.record()[5],"buyers")
        self.assertAlmostEqual(self.record()[2],250)
        self.step(15,4,price=102)
        self.assertEqual(self.record()[0],"open")
        self.step(16,5,price=101)
        record=self.record()
        self.assertEqual(record[0],"done")
        self.assertAlmostEqual(record[4],1.01*(1-FEE)*(1-BUFFER)/((1+FEE)*(1+BUFFER))-1)
        self.assertEqual(self.record(60)[0],"open")
        self.step(17,6,price=110)
        self.assertEqual(self.record(),record)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM depth_study").fetchone()[0],6)
        with tempfile.TemporaryDirectory() as d:
            data=report(self.db,Path(d),self.start+17*MINUTE,True)
            self.assertTrue(data["rows"])
            self.assertEqual(len((Path(d)/"depth-study.csv").read_text().splitlines()),7)

    def test_gap_cannot_replay_earlier_price(self):
        self.step(0,1)
        self.step(3,2)
        self.assertEqual(self.record()[0],"missed_entry")
        self.assertIsNone(self.record()[4])

    def test_missing_exit_remains_unknown(self):
        self.step(0,1)
        self.step(1,2)
        self.step(19,3)
        self.assertEqual(self.record()[0],"missed_exit")
        self.assertIsNone(self.record()[4])

    def test_partial_depth_cannot_earn_profit(self):
        self.step(0,1)
        self.step(1,2)
        self.step(16,3,amount=.05,price=130)
        self.assertEqual(self.record()[0],"no_sale")
        self.assertIsNone(self.record()[4])

    def test_skip_missing_turnover_or_late_snapshot(self):
        self.assertFalse(self.step(3,1))
        self.step(15,2)
        self.step(16,3,volume=0.)
        self.assertEqual(self.db.execute("SELECT DISTINCT state FROM depth_study").fetchall(),[("no_buy",)])
        self.assertFalse(self.step(24*60-30,4))

    def test_pressure_requires_both_sources(self):
        s=quote()
        s.bids=[(99.99,10)]
        self.assertEqual(signal(s)[2],"sellers")
        s.taker=s.volume
        self.assertEqual(signal(s)[2],"mixed")
        s.volume=s.taker=0
        self.assertEqual(signal(s)[2],"unknown")

    def test_live_audit_checks_prices_capacity_and_time(self):
        tape={("BTC",1):dict(t=0,bid_depth=60,ask_depth=40,buy_ratio=.55),
              ("BTC",2):dict(t=MINUTE,ask=100,capacity=500),
              ("BTC",3):dict(t=16*MINUTE,bid=102)}
        row=dict(asset="BTC",state="done",seq=1,entry_id=2,exit_id=3,
                 observed=0,entry=MINUTE,finished=16*MINUTE,bid_share=.6,taker_share=.55,
                 paid=250.,qty=250/(100*BUY),proceeds=250*102*SELL/(100*BUY),
                 gain=102*SELL/(100*BUY)-1)
        buy,sell,best=check(row,tape)
        self.assertAlmostEqual(buy,0)
        self.assertAlmostEqual(sell,0)
        self.assertAlmostEqual(best,row["gain"])
        for change in (dict(qty=3),dict(paid=251),dict(finished=18*MINUTE),dict(proceeds=300),
                       dict(taker_share=.5),dict(gain=1)):
            with self.assertRaises(ValueError):
                check(dict(row,**change),tape)

    def test_slightly_early_book_does_not_close_measurement(self):
        self.step(0,1)
        self.step(1,2)
        self.step(16-278/MINUTE,3,price=105)
        self.assertEqual(self.record()[0],"open")
        self.step(17,4,price=99)
        self.assertEqual(self.record()[0],"done")
        self.assertEqual(self.record()[3],self.start+17*MINUTE)
        self.assertLess(self.record()[4],0.)

    def test_matched_comparison_counts_slots_not_assets(self):
        rows=[]
        for i,symbol in enumerate(ASSETS):
            gain=.01 if i<2 else -.005
            rows.append(dict(slot=DAY,asset=symbol,horizon=15,state="done",observed=DAY,
                             entry=DAY+MINUTE,finished=DAY+16*MINUTE,seq=1,entry_id=2,exit_id=3,
                             bucket="buyers" if i<2 else "mixed",paid=100,proceeds=100*(1+gain),gain=gain))
        pair,=compare(rows)
        self.assertEqual(pair[3],2)
        self.assertAlmostEqual(pair[6],.015)
        self.assertFalse(compare(rows[:-1]))
        self.assertFalse(compare([*rows[:-1],dict(rows[-1],state="no_sale")]))
        self.assertFalse(compare([*rows[:-1],dict(rows[-1],finished=DAY+17*MINUTE)]))
        self.assertFalse(compare([*rows[:-1],dict(rows[-1],entry=DAY+MINUTE-1000)]))
        with self.assertRaises(ValueError):
            compare([*rows,rows[0]])
        with self.assertRaises(ValueError):
            compare([dict(rows[0],entry=DAY)])
        with self.assertRaises(ValueError):
            compare([dict(rows[0],proceeds=120)])

    def test_all_horizons_and_closing_day(self):
        self.step(0,1)
        self.step(1,2)
        self.step(16,3)
        self.step(61,4)
        self.step(211,5)
        for h in (15,60,210):
            self.assertEqual(self.record(h)[0],"done")
        # A late slot still supports the 15 minute comparison and no longer horizons.
        self.step(24*60-45,6)
        self.assertEqual(self.db.execute("SELECT horizon FROM depth_study WHERE slot=?",
                                        (2*DAY-2*STEP,)).fetchall(),[(15,)])
