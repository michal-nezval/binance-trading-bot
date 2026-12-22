import hashlib
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
import recovery32 as r


DAY="2026-03-01"
CUT=r.stamp(DAY)+r.STEP


def updates(cut=CUT,first=1):
    rows=[("ask",Decimal(i),Decimal(1),True,first,first,(cut-100)*10**6,cut-101)
          for i in range(11,16)]
    rows.extend(("bid",Decimal(i),Decimal(2),True,first,first,(cut-100)*10**6,cut-101)
                for i in range(6,11))
    return rows


def support(cut=CUT,first=1):
    return [(s,Decimal(p),Decimal(0),True,first,first,(cut-100)*10**6,cut-101)
            for s,p in (("bid",15),("ask",6))]


class Coverage(unittest.TestCase):
    def test_partial_book_must_prove_both_sides(self):
        book=r.Book()
        self.assertEqual(book.cut(updates(),CUT)[0],"shallow")
        self.assertEqual(book.cut(support(first=2)[:1],CUT)[0],"shallow")
        status,levels,*_=book.cut(support(first=3)[1:],CUT)
        self.assertEqual(status,"ok")
        self.assertEqual(levels[:4],(11,1,10,2))
        with self.assertRaises(ValueError):
            book.cut(updates(first=5),CUT)

    def test_deletion_only_gives_no_support(self):
        rows=[(s,p,q,False,*t) for s,p,q,_,*t in support()]
        self.assertEqual(r.Book().cut(updates()+rows,CUT)[0],"shallow")

    def test_receipt_must_be_before_cutoff_and_fresh(self):
        for delta in (0,-1,3001):
            rows=updates()+support()
            rows=[(*row[:6],(CUT-delta)*10**6,CUT-50) for row in rows]
            self.assertEqual(r.Book().cut(rows,CUT)[0],"stale")

    def test_gap_resets_support(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"source"
            p.write_bytes(b"test")
            digest=hashlib.sha256(b"test").hexdigest()
            def sample(c,path,start):
                first=1 if start==r.stamp(DAY) else 2
                slots={i:[] for i in range(-1,12)}
                slots[0]=updates(start+r.STEP,first)+(support() if first==1 else [])
                return slots
            with patch.object(r,"chunks",side_effect=sample), patch.object(r,"target",return_value=p):
                index={(DAY,"BTC",0):(None,1,1,digest),(DAY,"BTC",2):(None,2,2,digest)}
                rows=list(r.replay(None,index,DAY,"BTC",3))
                self.assertEqual((rows[0][2],rows[12][2],rows[24][2]),("ok","gap","shallow"))
                p.write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    list(r.replay(None,index,DAY,"BTC",3))

    def test_boundary_and_ever_positive(self):
        try:
            c=r.connection()
        except ModuleNotFoundError:
            self.skipTest("DuckDB not installed")
        with c, tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"delta.parquet"
            c.execute("""copy (select * from (values
                (1::bigint,'ask','6','5',1,5,1,'update'),
                (2,'ask','6','0',6,10,2,'update'),
                (300000000000,'bid','15','1',11,12,300000,'update'))
                as x(received_time,side,price,quantity,first_update_id,final_update_id,
                event_time,event_type)) to ? (format parquet)""",[str(path)])
            blocks=r.chunks(c,path,0)
            self.assertEqual(blocks[0],[("ask",6,0,True,1,10,2,2)])
            self.assertEqual(blocks[1][0][0:4],("bid",15,1,True))
