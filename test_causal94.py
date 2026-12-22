import tempfile
import unittest
from pathlib import Path

import causal94 as p


START=p.r.stamp("2026-03-01")
CUT=START+p.r.STEP


def snapshot(at,identity,amount="2"):
    return [(at*10**6,at-20,"snapshot",None,identity,identity,"BTCUSDC",s,str(price),amount)
            for i in range(100) for s,price in (("ask",101+i),("bid",100-i))]


def change(at,identity,amount="3"):
    return [(at*10**6,at-10,"update",identity,identity,None,"BTCUSDC","ask","101",amount)]


class CausalBook(unittest.TestCase):
    def setUp(self):
        self.c=p.r.connection()
        self.addCleanup(self.c.close)
        self.c.execute("set threads=1")

    def replay(self,rows):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"test.parquet"
            self.c.execute("""create or replace temp table orders(received_time bigint,
                event_time bigint,event_type varchar,first_update_id bigint,final_update_id bigint,
                last_update_id bigint,symbol varchar,side varchar,price varchar,quantity varchar)""")
            self.c.execute("insert into orders select "+",".join(["unnest(?)"]*10),
                           [list(c) for c in zip(*rows,strict=True)])
            self.c.execute("copy orders to ? (format parquet)",[str(path)])
            parsed=p.inspect(self.c,path,START,"BTC")
        return list(p.isolated(START,parsed,lambda _:p.r.Book()))

    def test_future_gap_and_new_snapshot(self):
        initial=snapshot(START,1)+change(CUT-10,2)
        before=self.replay(initial)
        rows=self.replay(initial+change(CUT,4)+snapshot(CUT+p.r.STEP,10,"4")+
                         change(CUT+2*p.r.STEP-10,11,"5"))
        self.assertEqual(before[0],rows[0])
        self.assertEqual(rows[0][3][:4],(101,3,100,2))
        self.assertEqual(rows[1][2],"gap")
        self.assertEqual(rows[2][3][:4],(101,5,100,4))

    def test_later_clock_reversal_does_not_change_prefix(self):
        prefix=snapshot(START,1)+change(CUT-1000,2)
        earlier=self.replay(prefix)
        rows=self.replay(prefix+change(CUT+100,3)+change(CUT-500,4,"999"))
        self.assertEqual(rows[0],earlier[0])
        self.assertEqual(rows[0][2],"ok")
        self.assertTrue(all(x[2]=="gap" for x in rows[1:]))

    def test_latest_valid_snapshot_overrides_old_orders(self):
        rows=self.replay(snapshot(START,1)+change(CUT-1500,2)+snapshot(CUT-1000,5,"9")
                         +change(CUT-100,6,"8"))
        self.assertEqual(rows[0][3][:4],(101,8,100,9))
        self.assertEqual(rows[1][2],"empty")

    def test_reset_after_broken_sequence(self):
        rows=self.replay(snapshot(START,1)+change(CUT-10,2)+change(CUT+1,7)
                         +change(CUT+2*p.r.STEP-1,8))
        self.assertEqual([x[2] for x in rows[:3]],["ok","gap","shallow"])

    def test_history_stops_at_breaks_and_day_boundary(self):
        table={("d","BTC",i):(None,10*i,10*i+9,"") for i in range(5)}
        self.assertEqual(len(p.history(table,("d","BTC",5),50)),5)
        table["d","BTC",2]=(15,20,29,"")
        self.assertEqual(len(p.history(table,("d","BTC",5),50)),3)
        del table["d","BTC",3]
        self.assertEqual(len(p.history(table,("d","BTC",5),50)),1)
        self.assertFalse(p.history(table,("d","BTC",5),51))
