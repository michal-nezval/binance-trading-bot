import unittest
from unittest.mock import patch

import numpy as np

import market92 as m
from candles92 import daily_path
import verify92 as v
import availability92 as a
import quality92


START=m.stamp("2026-01-01")*1000


def examples():
    # Ties in event time must retain exchange ID order.
    return np.array([
        [100,10,2,20,START+29_999_999,0],
        [101,12,1,12,START+30_000_000,1],
        [102,9,3,27,START+54_999_999,0],
        [103,10,4,40,START+55_000_000,1],
        [104,11,1,11,START+55_000_000,0],
        [105,13,1,13,START+m.MINUTE,1],
    ],dtype=float)


def blank():
    return np.zeros((1440,len(m.COLUMNS)))


class MinuteTests(unittest.TestCase):
    def test_quality_completion_requires_complete_current_sources(self):
        state=dict(state="running",updated=100,completed=14,total=15)
        self.assertFalse(quality92.ready(state,"done",120))
        for edit in [dict(state="done"),dict(updated=-2000),dict(state="paused"),
                     dict(state="done",completed=15,errors=["missing"])]:
            with self.assertRaises(ValueError):
                quality92.ready({**state,**edit},"done",120)
        self.assertTrue(quality92.ready({**state,"state":"done","completed":15},"done",120))

    def test_book_cut_verification(self):
        cut=START//1000+300000
        levels=[str(v) for i in range(5) for v in (101+i,2,100-i,3)]
        row=[str(cut),"updates","ok",str(cut-30),str(cut*10**6-1),*levels]
        self.assertEqual(a.decode(row,cut),"updates")
        for i,vv in [(0,str(cut+1)),(4,str(cut*10**6)),(3,str(cut-3001)),
                     (5,"100"),(9,"101"),(6,"0"),(8,"nan"),(2,"gap")]:
            bad=row.copy()
            bad[i]=vv
            with self.assertRaises(ValueError):
                a.decode(bad,cut)
        gap=[str(cut),"excluded","gap"]+[""]*22
        self.assertEqual(a.decode(gap,cut),"gap")
        gap[-1]="1"
        with self.assertRaises(ValueError):
            a.decode(gap,cut)

    def test_price_range_groups(self):
        prices=np.full((1440,8),100.)
        prices[:5,6]=0
        prices[9,1]=101
        self.assertEqual(list(a.groups(prices)[:3]),["no_trades","range_ge_50bp","range_lt_50bp"])

    def test_reference_windows_and_day_end(self):
        x=examples()
        panel=blank()
        m.accumulate(panel,x,START,None)
        panel[2:,:4]=13
        rows=[f"{int(i)},{p},{q},{amt},{int(t)},{bool(sell)},True\n".encode()
              for i,p,q,amt,t,sell in x]
        np.testing.assert_array_equal(panel[:15],v.decode_window(rows,START,12))
        end=START+1440*m.MINUTE
        data=blank()
        data[:,:4]=13
        x[-1,4]=end-1
        m.accumulate(data,x[-1:],START,None)
        meta=dict(trades=1,first=105,last=105,empty=1439)
        v.inspect_day(data,"2026-01-01",meta)
        data[-1,-1]=end
        with self.assertRaises(ValueError):
            v.inspect_day(data,"2026-01-01",meta)
        data[-1,-1]=end-1
        data[-1,16]=14
        with self.assertRaises(ValueError):
            v.inspect_day(data,"2026-01-01",meta)

    def test_exact_windows_and_batches(self):
        x=examples()
        for split in range(1,len(x)):
            panel=blank()
            last=m.accumulate(panel,x[:split],START,None)
            end=m.accumulate(panel,x[split:],START,last)
            self.assertEqual(end,(105,START+m.MINUTE))
            np.testing.assert_array_equal(panel[0],[
                10,12,9,11,11,110,5,58,3,6,27,40,2994,38,52,11,40,START+55_000_000])
            np.testing.assert_array_equal(panel[1],[
                13,13,13,13,1,13,1,0,0,0,0,13,169,0,0,0,0,START+m.MINUTE])

    def test_corrupt_rows(self):
        for i,j,value in [(1,0,102),(0,0,-1),(0,1,0),(1,3,13),(0,2,np.nan),
                          (0,4,START-1),(-1,4,START+1440*m.MINUTE),
                          (2,4,START),(0,5,2)]:
            x=examples()
            x[i,j]=value
            with self.subTest(i=i,j=j,value=value),self.assertRaises(ValueError):
                m.accumulate(blank(),x,START,None)
        for last in [(98,START),(99,START+m.MINUTE)]:
            with self.assertRaises(ValueError):
                m.accumulate(blank(),examples(),START,last)

    def test_empty_minutes_and_candle_disagreements(self):
        panel=blank()
        m.accumulate(panel,examples()[-1:],START,None)
        ref=np.zeros((1440,8))
        ref[0,:4]=12
        ref[1:,:4]=13
        ref[1,4:]=[1,13,1,0]
        self.assertEqual(m.finalize(panel,ref,12),(1439,0))
        self.assertTrue((panel[2:,4:]==0).all())
        self.assertEqual(panel[-1,3],13)
        for j in range(8):
            bad=ref.copy()
            bad[1,j]+=1
            with self.assertRaises(ValueError):
                m.finalize(panel.copy(),bad,12)
        panel[2,16]=1
        with self.assertRaises(ValueError):
            m.finalize(panel,ref,12)

    def test_cross_day_grid(self):
        with patch.object(m,"DAYS",("a","b")),patch.object(m,"ASSETS",("BTC",)):
            records={(d,"BTC"):dict(first=i,last=i,trades=1,empty=1439,max_error=0)
                     for i,d in enumerate(m.DAYS)}
            self.assertEqual(m.reconcile(records)["boundaries"],1)
            records["b","BTC"]["first"]=2
            with self.assertRaises(ValueError):
                m.reconcile(records)
            del records["b","BTC"]
            with self.assertRaises(ValueError):
                m.reconcile(records)

    def test_boundary_of_archive(self):
        self.assertEqual(daily_path("2026-12-19","BTC").name,"BTCUSDC-1m-2026-12-19.zip")
        for d,a in [("2026-12-20","BTC"),("2026-12-19","../BTC")]:
            with self.assertRaises(ValueError):
                daily_path(d,a)
