import sqlite3
import tempfile
import unittest
import threading
import history24_transfer as net
from pathlib import Path
from unittest.mock import patch
import history24 as h
import history24_source as src


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        h.inventory(self.db)

    def test_capacity_includes_rejected_files_and_ignores_partial_days(self):
        days = next(src.weeks())
        rows = list(h.tasks(days))
        rows.append(("2026-11-08",1,"BTC","orderbook"))
        self.db.executemany("insert into items(day,h,asset,kind,ok,size) values(?,?,?,?,0,?)",
                            [(*r,100 if r[0] in days else 9000000) for r in rows])
        forecast = h.capacity_usdc(self.db,10_000_000)
        self.assertEqual(forecast["days"],7)
        self.assertEqual(forecast["estimate"],540*216*100)
        self.assertLess(forecast["headroom"],0)
        self.db.execute("delete from items where day=? and kind='agg'",(days[0],))
        self.assertIsNone(h.capacity_usdc(self.db,10_000_000)["estimate"])

    def test_limit_with_pending_file_and_free_space(self):
        self.assertEqual(src.LIMIT,400_000_000_000)
        self.assertEqual(src.RESERVE,50_000_000_000)
        self.assertEqual(src.PAYLOAD,350_000_000_000)
        self.assertEqual(src.FLOOR,40_000_000_000)
        n = src.MAX+1024
        src.check_space(src.PAYLOAD-n,n,src.FLOOR+n)
        for used,available in [(src.PAYLOAD-n+1,src.FLOOR+n),(0,src.FLOOR+n-1)]:
            with self.assertRaises(h.Full):
                src.check_space(used,n,available)

    @patch.object(h.shutil, "disk_usage")
    @patch.object(h, "usage", return_value=0)
    def test_pipelined_downloads_are_bounded_and_committed_in_order(self, usage, disk):
        disk.return_value.free = src.FLOOR + src.MAX + 1024
        worker=h.Worker(self.db,None)
        jobs=[("2026-11-02",0,a,"agg") for a in src.ASSETS]
        barrier=threading.Barrier(net.THREADS,timeout=4)
        def fake_get(item):
            barrier.wait()
            return item
        out=[]
        with patch.object(worker,"pause"),patch.object(worker,"needed",return_value=True),patch.object(worker.transfer,"get",side_effect=fake_get):
            for item in worker.pipeline(jobs):
                self.assertLessEqual(len(worker.pending),net.THREADS)
                out.append(worker.pending.pop(item).result())
        self.assertEqual(out,jobs)
        self.assertFalse(worker.pending)

    def test_anonymous_pacing_and_auth(self):
        now=[0.]
        def pause(seconds):
            now[0]+=max(0.,seconds)
        t=net.Transfer(pause)
        url="https://api.cryptohftdata.com/download?file=binance_spot/2026-11-01/00/BTCUSDT_orderbook.parquet"
        with patch.object(net.time,"monotonic",side_effect=lambda:now[0]),patch.object(net,"public",return_value=b"data"):
            times=[]
            for _ in range(120):
                self.assertEqual(t.hour(url,120),b"data")
                times.append(now[0])
            self.assertTrue(all(b-a>=60 for a,b in zip(times,times[60:])))
        auth=net.Transfer(pause,"example")
        with patch.object(net,"authenticated",side_effect=[b'{"jwt_token":"sample"}',b"A",b"B"]) as api:
            self.assertEqual(auth.hour(url,120),b"A")
            self.assertEqual(auth.hour(url,120),b"B")
            self.assertEqual(api.call_count,3)
            self.assertEqual(api.call_args.args[1],{"Authorization":"Bearer sample"})
            with self.assertRaises(ValueError):
                auth.hour("https://example.invalid/",120)

    def test_isolated_usdc_archive_and_budget(self):
        item=("2026-11-01",0,"ADA","orderbook")
        self.assertNotEqual(src.target(*item),src.target(*item,quote="USDC"))
        with self.assertRaises(ValueError):
            src.target(*item,quote="USD")
        with patch.object(net,"public",return_value=b"parquet") as read:
            t=net.Transfer(lambda delay:None,quote="USDC")
            self.assertEqual(t.get(item),b"parquet")
            self.assertTrue(read.call_args.args[0].endswith("/00/ADAUSDC_orderbook.parquet"))
        with patch.object(h,"usage",side_effect=lambda q:src.PAYLOAD-src.MAX if q=="USDT" else 10), \
                patch.object(h.shutil, "disk_usage") as disk:
            disk.return_value.free = src.FLOOR + src.MAX + 1024
            w=h.Worker(self.db,None,quote="USDC")
            with patch.object(w,"pause"),patch.object(w,"needed",return_value=True),self.assertRaises(h.Full):
                list(w.pipeline([item]))

    def test_scheduled_quote_requires_opt_in_and_usdt_pause(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(h,"ROOT",Path(tmp)), \
                patch.object(h,"STOP",Path(tmp)/"pause"):
            self.assertEqual(h.scheduled_quote(),"USDT")
            h.STOP.touch()
            self.assertEqual(h.scheduled_quote(),"USDT")
            (h.ROOT/"preferred_quote").write_text("USDC",encoding="ascii")
            self.assertEqual(h.scheduled_quote(),"USDC")
            h.STOP.unlink()
            self.assertEqual(h.scheduled_quote(),"USDT")

    def test_full_day_prints_include_last_second(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw,agg = (Path(tmp)/(n+".zip") for n in ("raw","agg"))
            with h.ZipFile(agg,"w") as archive:
                archive.writestr("agg.csv","1,5,0.2,20,20,0,False,True\n2,5,0.2,21,21,86399999999,True,True\n")
            for i in [21,22]:
                with h.ZipFile(raw,"w") as archive:
                    archive.writestr("raw.csv",f"20,5,0.2,1,0,False,True\n{i},5,0.2,1,86399999999,True,True\n")
                if i==21:
                    self.assertEqual(h.verify_raw(raw,agg,0,full_day=True)["actual"],2)
                else:
                    with self.assertRaises(ValueError):
                        h.verify_raw(raw,agg,0,full_day=True)

    def test_zip_payload_still_checks_hash(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(src,"ROOT",Path(tmp)):
            with self.assertRaises(ValueError):
                src.aggregate("2026-11-05","ADA",payload=(b"invalid",b"bad"))
            self.assertFalse(any(f.is_file() for f in Path(tmp).rglob("*")))

    def test_raw_trade_recovery_requires_all_ids_and_exact_volume(self):
        with tempfile.TemporaryDirectory() as tmp:
            agg,raw = (Path(tmp)/(name+".zip") for name in ("agg","raw"))
            with h.ZipFile(agg,"w") as archive:
                archive.writestr("agg.csv","1,5,0.3,20,21,2000000,False,True\n")
            for second in ("21,5,0.2,1,2000000,False,True\n","",
                           "22,5,0.2,1,2000000,False,True\n","21,5,0.3,1,2000000,False,True\n"):
                with h.ZipFile(raw,"w") as archive:
                    archive.writestr("raw.csv","20,5,0.1,0.5,2000000,False,True\n"+second)
                if second.startswith("21,5,0.2"):
                    self.assertEqual(h.verify_raw(raw,agg,0),dict(matched=1,actual=2))
                else:
                    with self.assertRaises(ValueError):
                        h.verify_raw(raw,agg,0)

    def test_plan_is_disjoint_and_contains_all_pairs(self):
        plan = list(src.weeks())
        days = [d for block in plan for d in block]
        self.assertEqual((days[0],days[6]),("2026-11-01","2026-11-07"))
        self.assertEqual(len(set(days)),len(days))
        self.assertEqual(len(days),(src.LAST-src.EARLIEST).days+1)
        jobs = list(h.tasks(plan[0]))
        self.assertEqual(len(set(jobs)),7*8*27)
        self.assertEqual(sum(r[3]=="orderbook" for r in jobs),1344)

    def test_reject_bad_payload_without_partial_file(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(src,"ROOT",Path(tmp)), \
                patch.object(src,"public",return_value=b"not a parquet archive"):
            with self.assertRaises(ValueError):
                src.parquet("2026-11-05",14,"ADA","orderbook")
            with self.assertRaises(ValueError):
                src.aggregate("2026-11-05","ADA")
            self.assertFalse(any(p.is_file() for p in Path(tmp).rglob("*")))

    def test_week_boundary_and_gating(self):
        days = ["2026-11-01","2026-11-02"]
        self.assertFalse(h.acceptable(*h.assess(self.db,days)))
        for d,t,a,k in h.tasks(days):
            if k=="raw":
                continue
            first = (t + 24*days.index(d))*10
            self.db.execute("insert into items values(?,?,?,?,?,?,?,?,?,?,?)",
                            (d,t,a,k,100,1,"hash",1,"{}",first,first+10))
        rows,joins = h.assess(self.db,days)
        self.assertEqual(joins,[])
        self.assertTrue(h.acceptable(rows,joins))
        self.db.execute("update items set first_id=242 where day=? and kind='orderbook' and h=0",(days[1],))
        rows,joins = h.assess(self.db,days)
        self.assertEqual(len(joins),8)
        self.assertFalse(h.acceptable(rows,joins))
        self.assertEqual(len(h.assess(self.db,days[1:])[1]),8)
        self.db.execute("update items set first_id=240 where day=? and kind='orderbook' and h=0",(days[1],))
        self.db.execute("update items set ok=0 where kind='trades' and asset='BNB'")
        self.assertFalse(h.acceptable(*h.assess(self.db,days)))
        self.db.execute("""insert into items select day,h,asset,'raw',size,mtime,digest,1,detail,
                       first_id,last_id from items where kind='trades' and asset='BNB'""")
        self.assertTrue(h.acceptable(*h.assess(self.db,days)))
        self.db.execute("update items set ok=1")
        self.db.execute("update items set ok=0 where kind='orderbook' and asset='BTC' and h in (5,6)")
        self.assertFalse(h.acceptable(*h.assess(self.db,days)))

    def test_windows_do_not_bridge_resets_missing_hours_or_missing_trades(self):
        days=["2026-11-02"]
        day=days[0]
        for d,t,a,k in h.tasks(days):
            if a!="BTC" or k=="raw" or (k=="orderbook" and t==10):
                continue
            start=10*t+int(t==6)
            self.db.execute("insert into items values(?,?,?,?,?,?,?,?,?,?,?)",
                (d,t,a,k,100,1,"hash",int(t not in (2,3)),"{}",start,10*(t+1)))
        self.db.execute("insert into failures values(?,14,'BTC','orderbook','changed checksum')",(day,))
        windows=list(h.segments(self.db,days))
        self.assertFalse(list(h.segments(self.db,days,require_raw=True)))
        midnight=h.stamp(day)
        self.assertEqual([((s.start-midnight)//h.HOUR,(s.stop-midnight)//h.HOUR) for s in windows],
                         [(0,2),(4,6),(6,10),(11,14),(15,24)])
        s=windows[1]
        self.assertFalse(s.permits(s.earliest-1,s.stop-1))
        self.assertTrue(s.permits(s.earliest,s.stop-1))
        self.assertFalse(s.permits(s.earliest,s.stop))
        self.assertFalse(s.permits(s.cutoff,s.stop-1))
        self.db.execute("update items set ok=0 where kind='trades'")
        self.assertFalse(list(h.segments(self.db,days)))
        self.db.execute("insert into items select day,h,asset,'raw',size,mtime,digest,1,detail,first_id,last_id from items where kind='trades'")
        self.assertEqual(list(h.segments(self.db,days)),windows[1:])

    def test_partial_week_followed_by_good_week_and_restart(self):
        plan=[["2026-11-01"],["2026-11-08"]]
        with tempfile.TemporaryDirectory() as tmp, patch.object(h,"OUT",Path(tmp)), \
                patch.object(h,"weeks",side_effect=lambda:iter(plan)),patch.object(h,"usage",return_value=0):
            worker=h.Worker(self.db,None)
            def process(item):
                d,t,a,k=item
                if k=="raw":
                    return
                if d==plan[0][0] and t==3 and a=="ADA":
                    raise ValueError("isolated corrupt file")
                ok=not (d==plan[0][0] and a=="BTC" and t in (2,3))
                self.db.execute("insert into items values(?,?,?,?,?,?,?,?,?,?,?)",
                                (*item,10,1,"hash",int(ok),"{}",t,t+1))
            with patch.object(worker,"process",side_effect=process),patch.object(worker,"pause"), \
                    patch.object(worker,"needed",return_value=False), \
                    patch.object(worker,"publish"),self.assertLogs("history24",level="WARNING"):
                self.assertEqual(worker.work(),"done")
                self.assertEqual(worker.work(),"done")
            self.assertEqual(self.db.execute("select * from completed order by start").fetchall(),
                             [(plan[0][0],0),(plan[1][0],1)])
            for name in ("segments","files","pairs","joins","missing"):
                self.assertTrue((Path(tmp)/plan[0][0]/(name+".csv")).exists())
            self.assertIn("isolated corrupt file",(Path(tmp)/plan[0][0]/"missing.csv").read_text())

    def test_synthetic_snapshot_and_update_sequence(self):
        if not (h.BASE/"data/quality24/packages").is_dir():
            self.skipTest("DuckDB optional for offline audit")
        with h.connection() as c, tempfile.TemporaryDirectory() as tmp:
            start=h.stamp("2026-11-01")
            c.execute("""create table levels as select ?::bigint as received_time, ?::bigint as event_time,
                'ADAUSDT' as symbol,'snapshot' as event_type,NULL::bigint as first_update_id,
                50::bigint as final_update_id,50::bigint as last_update_id,
                if(i<100,'bid','ask') as side,cast(i+1 as varchar) as price,'1' as quantity
                from range(200) t(i)""",[start*1000000,start])
            c.execute("""insert into levels values (?,?,'ADAUSDT','update',51,53,NULL,'bid','1','0')""",
                      [(start+500)*1000000,start+400])
            for i,sql in enumerate(["select 1","update levels set first_update_id=52 where event_type='update'",
                                    "delete from levels where event_type='snapshot'"]):
                c.execute(sql)
                p = Path(tmp)/f"{i}.parquet"
                c.execute("copy levels to ? (format parquet)",[str(p)])
                self.assertEqual(h.validate_book(c,("2026-11-01",0,"ADA"),p)[1],i==0)
                self.assertFalse(h.validate_book(c,("2026-11-01",0,"ADA"),p,quote="USDC")[1])
