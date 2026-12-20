import json
import sqlite3
import unittest
from contextlib import closing

from midnight_drill import ACCOUNTS,ASSETS,CASES,DAY,STEP,MIN,clone,play
from midnight_observations import Point,align,inspect
import daily_calendar
import entry_budget


class ObservationTests(unittest.TestCase):
    def test_alignment_rejects_ambiguous_stale_and_reused_books(self):
        samples=[Point(t,t,1.,1.001,100.,20.) for t in (1000,3000,60000,100000)]
        paired=align([2000,61000,62000,116000],samples)
        self.assertEqual(list(paired),[61000])
        self.assertEqual(paired[61000].update_id,60000)

    def test_last_sample_before_due_and_first_on_time(self):
        due=STEP
        times=[due-3*MIN+9000,due-2*MIN+9000,due-MIN+2000,due-MIN+9000,due+9000]
        books={t:Point(t-500,i+1,100.,100.01,d,1000.) for i,(t,d) in
               enumerate(zip(times,[500,600,300,700,400]))}
        result,now,rows=inspect(times,books,due)
        self.assertEqual((result,now),("pass",times[-1]))
        self.assertEqual([r[2] for r in rows],[1,2,4])
        self.assertEqual(inspect(times[:-1],books,due)[0],"late")
        del books[times[3]]
        self.assertEqual(inspect(times,books,due)[0],"missing")

    def test_isolated_ledger_and_cases(self):
        anchor,start=DAY+4*STEP,2*DAY
        with closing(sqlite3.connect(":memory:")) as src:
            src.executescript("""
                CREATE TABLE liquidity(id INTEGER PRIMARY KEY,state);
                CREATE TABLE quotes(asset,t,o,h,l,c,PRIMARY KEY(asset,t));
                CREATE TABLE fills(t,asset,side,qty,value,pnl,reason,depth,account);
                CREATE TABLE dynamic_checks(t,asset,phase,anchor,result,seq,samples,qty,cost,net,PRIMARY KEY(t,asset,phase));
            """)
            daily_calendar.prepare(src)
            entry_budget.prepare(src)
            with src:
                for k in ACCOUNTS:
                    s=dict(cash=10000.,positions={},start=DAY,decision=0,ids={a:10 for a in ASSETS})
                    src.execute("INSERT INTO liquidity VALUES(?,?)",(k,json.dumps(s)))
                for a in ASSETS:
                    for j in range(1,18):
                        close=99 if j==1 and a=="SOL" else 100
                        src.execute("INSERT INTO quotes VALUES(?,?,?,?,?,?)",(a,anchor-j*STEP,100,100,99,close))
            for case in CASES:
                with closing(clone(src)) as db:
                    result=play(db,anchor,start,[i*MIN+10000 for i in range(98)],case)
                    self.assertTrue(all(r[2]=="SOL" for r in result))
                    self.assertEqual(result[1][-1],0)
                    if case=="stop":
                        self.assertEqual(result[1][-2],"Stop-loss")
            self.assertEqual(src.execute("SELECT COUNT(*) FROM fills").fetchone()[0],0)
            self.assertEqual(src.execute("SELECT COUNT(*) FROM dynamic_checks").fetchone()[0],0)
            self.assertEqual(src.execute("SELECT COUNT(*) FROM quotes").fetchone()[0],17*len(ASSETS))
