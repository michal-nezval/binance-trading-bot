import tempfile
import unittest
from pathlib import Path
from depth35 import probes, walk, connection, FEE, STEP


class Depth(unittest.TestCase):
    def test_book_cost_charges_one_spread(self):
        spread,cost,depth = walk([(99.99,10)],[(100.01,10)])
        self.assertAlmostEqual(spread,2.)
        self.assertAlmostEqual(cost,(100.01*(1+FEE)/(99.99*(1-FEE))-1)*10000)
        self.assertAlmostEqual(depth,999.9)
        self.assertIsNone(walk([(99.99,.1)],[(100.01,10)])[1])
        self.assertIsNone(walk([(99.99,10)],[(100.01,.1)])[1])
        with self.assertRaises(ValueError):
            walk([(100,10)],[(99,10)])

    def test_exact_receipt_cutoff_and_zero_size(self):
        with connection() as c, tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"test.parquet"
            c.execute("""create table levels(event_type varchar,received_time bigint,
                            event_time bigint,side varchar,price double,quantity double)""")
            t=60000
            c.executemany("insert into levels values (?,?,?,?,?,?)",[
                ("snapshot",0,0,"bid",99.99,10),("snapshot",0,0,"ask",100.01,10),
                ("snapshot",0,0,"ask",100.05,10),("snapshot",0,0,"bid",99.95,10),
                ("update",t*1000000,t-1,"ask",100.01,0),
                ("update",t*1000000+1,t,"ask",100.01,15),
                ("update",(t+STEP)*1000000,t+STEP-2,"bid",99.99,0),
                ("update",(t+STEP)*1000000,t+STEP-2,"bid",99.99,12)])
            c.execute("copy levels to ? (format parquet)",[str(path)])
            rows=list(probes(c,path,0))
            self.assertEqual([r[1] for r in rows],["ok","ok","stale","stale"])
            self.assertAlmostEqual(rows[0][3],1e4*.06/100.02)
            self.assertAlmostEqual(rows[1][3],2.)
