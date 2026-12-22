import csv
import gzip
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from decimal import Decimal

import anchor32 as a


DAY = "2026-03-01"
SYMBOL = "BTCUSDC"


def indexed(first, last, **changes):
    detail = dict(updates=10, first_update=first, invalid=0, reversed=0, breaks=0, snapshots=0)
    detail.update(changes)
    return detail, last, "unused"


class MonthlyAnchor(unittest.TestCase):
    def test_follow_only_consecutive_ids_for_same_market(self):
        i = {(DAY, 0, "BTC"): indexed(12, 21), (DAY, 1, "BTC"): indexed(22, 36),
             (DAY, 2, "ETH"): indexed(37, 45)}
        self.assertEqual(a.chain(i, DAY, SYMBOL, 16), (2, "missing"))
        self.assertEqual(a.chain(i, DAY, SYMBOL, 10), (0, "id_gap"))
        i[DAY,1,"BTC"] = indexed(23,36)
        self.assertEqual(a.chain(i, DAY, SYMBOL, 16), (1, "id_gap"))
        for flag in ("snapshots", "breaks", "invalid", "reversed"):
            i[DAY,1,"BTC"] = indexed(22,36, **{flag:1})
            self.assertEqual(a.chain(i, DAY, SYMBOL, 16)[0], 1)

    def test_deletion_never_exposes_unseen_level(self):
        book = {"ask":{Decimal(i):1 for i in range(11,17)}, "bid":{Decimal(i):1 for i in range(6,11)}}
        self.assertEqual(len(a.top5(book,(15,6))),20)
        change = [("ask","11","0",17,19,9000000,8), ("bid","10","0.25",17,19,9000000,8)]
        with self.assertRaises(ValueError):
            a.apply(book,change,15)
        self.assertEqual(a.apply(book,change,16),(19,9000000,8))
        self.assertEqual(book["bid"][10], Decimal(".25"))
        self.assertNotIn(11,book["ask"])
        self.assertIsNone(a.top5(book,(15,6)))

    def test_reference_at_cutoff_cannot_leak_into_receipt_comparison(self):
        cut = a.stamp(DAY)+a.STEP
        with tempfile.TemporaryDirectory() as tmp, patch.object(a,"ROOT",Path(tmp)):
            path = Path(tmp)/(DAY+"-"+SYMBOL+".csv.gz")
            with gzip.open(path,"wt",newline="",encoding="ascii") as f:
                w = csv.writer(f)
                w.writerow(a.FIELDS)
                for event,rx,q in [(-3000,-2000,1),(-1500,0,2),(-1200,5,3),
                                   (23*a.STEP*1000,23*a.STEP*1000+1,4)]:
                    w.writerow(["binance", SYMBOL,cut*1000+event,cut*1000+rx]+[q]*20)
            ref,aligned = a.reference(DAY,SYMBOL,{cut-3,cut-2})
            self.assertEqual(ref[cut],(1,)*20)
            self.assertEqual(aligned[cut-3][0],(1,)*20)
            self.assertIsNone(aligned[cut-2])
            self.assertNotIn(cut+a.STEP,ref)

    def test_exchange_time_and_receipt_time_are_different_checks(self):
        result = list(a.compare({500:("ok",(1,),490,497000000)},
                                {500:(2,)},{490:((1,),492000)}))
        self.assertEqual(result,[(500,"mismatch","match",-5000)])

    def test_midnight_uses_next_day_and_carries_only_verified_state(self):
        i = {}
        d2 = "2026-03-02"
        def updates(c,path,start,previous):
            return [[("bid","10","1",previous+j,previous+j,
                      (start+j*a.STEP-1)*1_000_000,start+j*a.STEP-1)] for j in range(1,13)]
        book = {"ask":{Decimal(i):1 for i in range(11,16)}, "bid":{Decimal(i):1 for i in range(6,11)}}
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"data"
            p.write_bytes(b"sample")
            for h in range(25):
                detail,end,_=indexed(12*h+1,12*h+12)
                i[DAY if h<24 else d2,h%24,"BTC"]=detail,end,a.hashlib.sha256(b"sample").hexdigest()
            with patch.object(a,"target",return_value=p) as path, patch.object(a,"seed",return_value=(0,book)), \
                    patch.object(a,"batches",side_effect=updates):
                result=a.reconstruct(None,DAY,SYMBOL,i,25)
                self.assertEqual(len(result),300)
                self.assertEqual(result[a.stamp(d2)+a.HOUR][0],"ok")
                path.assert_called_with(d2,0,"BTC","orderbook",quote="USDC")

    def test_first_update_covering_snapshot_and_boundary(self):
        try:
            c = a.connection()
        except ModuleNotFoundError:
            self.skipTest("DuckDB not installed")
        with c, tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp)/"source.parquet"
            c.execute("""copy (select * from (values
                (1::bigint,'ask','1','5',1,5,1,'update'),
                (2,'ask','1','1',6,10,2,'update'),
                (3,'ask','1','3',11,12,3,'update'),
                (300000000000,'ask','1','0',13,14,300000,'update'))
                as x(received_time,side,price,quantity,first_update_id,final_update_id,
                event_time,event_type)) to ? (format parquet)""",[str(file)])
            blocks = a.batches(c,file,0,7)
            self.assertEqual(blocks[0],[["ask","1","3",6,12,3,3]])
            self.assertEqual(blocks[1],[["ask","1","0",13,14,300000000000,300000]])
