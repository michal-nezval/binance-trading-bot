import unittest
import numpy as np

from dynamic_books import rebuild
from exits import Exit,MARKETS,fill


def event(time,side,price,qty,initial=False):
    return ["binance","SOLUSDT",0,time*1000,str(initial).lower(),side,price,qty]


class HistoryTests(unittest.TestCase):
    def test_receipt_time_deletes_replacement_and_no_lookahead(self):
        events=[event(1,"bid",100,5,True),event(1,"ask",101,3,True),
                event(2,"bid",100,10),event(4,"bid",100,0),event(4,"bid",99,4),
                event(6,"bid",90,2,True),event(6,"ask",91,4,True),event(7,"bid",90,6),
                event(9,"bid",90,0)]
        a,b,c=list(rebuild(events,"SOLUSDT",[3,5,8]))
        self.assertEqual(a.bids,[(100,10)])
        self.assertEqual(b.bids,[(99,4)])
        self.assertEqual(c.asks,[(91,4)])
        self.assertEqual(c.bids,[(90,6)])

    def test_bad_books_rejected(self):
        events=[event(1,"bid",100,5,True),event(1,"ask",101,3,True),event(2,"bid",100,10)]
        for rows,times in [(events,[4]),(events+[event(30000,"bid",100,1)],[20000]),
                           (events+[event(3,"ask",99,8),event(5,"ask",99,0)],[4])]:
            with self.assertRaises(ValueError):
                list(rebuild(rows,"SOLUSDT",times))

    def test_hourly_exit_once_after_fees_and_on_later_minute(self):
        rule=Exit("extra",hold=1440,lead=30,target=.006,review_loss=True)
        bars=np.tile([100.,101.,99.,100.,1e6,100.,10000.,5e5],(1411,1))
        bars[60,3]=100.1
        bars[61,5]=95.
        _,r=fill(bars,125.,1000.,rule,MARKETS[0])
        self.assertEqual(r[4:6],(66,"hour"))
        self.assertAlmostEqual(r[3],r[0]*100*.9995*.999)
        bars[60,3]=100.5
        _,r=fill(bars,125.,1000.,rule,MARKETS[0])
        self.assertEqual(r[5],"time")
        bars[60,3]=100.1
        bars[61,2]=89.
        _,r=fill(bars,125.,1000.,rule,MARKETS[0])
        self.assertEqual(r[4:6],(62,"stop"))
