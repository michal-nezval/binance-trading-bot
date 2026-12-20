import unittest

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from book_stress import crossed,engine,MARKETS
    from exits import Order,Exit
    from test_exits import candle
    from technicals import guarded_budget
    from engine import Costs
    from book_retry import primary
    from book_pairs import compare,paired_snapshots
    from spot_archive import ASSETS
    from dataclasses import replace


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class BookStressTests(unittest.TestCase):
    def test_spread_changes_prices_only_and_leaves_source_intact(self):
        b=np.array([candle(100.)]*8)
        c=crossed(b,1,.0006)
        self.assertAlmostEqual(c[1,5],100.03)
        self.assertAlmostEqual(c[2,5],99.97)
        np.testing.assert_array_equal(b[:,[4,6,7]],c[:,[4,6,7]])
        self.assertTrue(np.all(b[:,5]==100.))

    def test_guard_before_book_and_block_wide_spread(self):
        o=Order("ADAUSDT",0,100,6000,.35)
        for rule,expected in (("original",2000.),("both",500*Costs().buy),("stress",0.)):
            audit=[]
            execute=engine(rule,{"ADA":(500.,.0002,100.,.00081)},{},{},audit)
            result=execute([(0,[(o,[candle(100.)]*241)])],Exit("time",lead=30),MARKETS[0],
                           budget=guarded_budget,capital=10000,record=None)
            self.assertAlmostEqual(audit[0][3],3500.)
            self.assertAlmostEqual(audit[0][4],2000.)
            self.assertAlmostEqual(audit[0][7],expected)
            self.assertAlmostEqual(result[1][0][5],expected)

    def test_depth_retry_is_not_reused_by_a_volume_limited_neighbor(self):
        events=[]
        params={a:(500.,.0004,200.,.0006) for a in ("ADA","LINK")}
        execute=primary("both",params,True,events)
        first=[candle(100.)]*241
        second=first.copy()
        second[0]=candle(100.,100)
        orders=[(Order(a+"USDT",0,100,750,.2),b) for a,b in (("ADA",first),("LINK",second))]
        _,log,_=execute([(0,orders)],Exit("time",lead=30),MARKETS[0],
                        budget=guarded_budget,capital=10000,record=None)
        self.assertEqual(len(events),1)
        self.assertEqual(events[0][0],"ADAUSDT")
        self.assertAlmostEqual(events[0][-1],250*Costs().buy)
        self.assertAlmostEqual(log[0][5],750*Costs().buy)
        self.assertAlmostEqual(log[1][5],200*1.0002*Costs().buy)

    def test_stop_after_first_fill_prevents_retry_and_uses_bid(self):
        events=[]
        execute=primary("both",{"ADA":(500.,.0004,200.,.0006)},True,events)
        bars=[candle(85.)]*241
        b=list(candle(100.))
        b[2]=91.
        bars[0]=b
        orders=[(Order("ADAUSDT",0,100,750,.2),bars)]
        _,log,_=execute([(0,orders)],Exit("time",lead=30),MARKETS[0],
                        budget=guarded_budget,capital=10000,record=None)
        self.assertFalse(events)
        self.assertEqual(log[0][7],"stop")
        self.assertAlmostEqual(log[0][6],log[0][3]*85*.9998*Costs().sell)

    def test_adjacent_quotes_keep_first_attempt_and_tighten_second(self):
        bars=[candle(100.)]*241
        args=(Order("ADAUSDT",0,100,750,.2),bars,replace(MARKETS[0],delay=0),
              Exit("time",lead=30),750.,(500.,.0004))
        spent,gain=compare(*args,(30.,.0005))
        self.assertAlmostEqual(spent,30*Costs().buy)
        self.assertLess(gain,0.)
        self.assertIsNone(compare(*args,(30.,.001)))
        self.assertIsNone(compare(*args,(8.,.0001)))

    def test_missing_or_premature_second_quote_is_not_replayed(self):
        def batch(t):
            return [dict(observed_ms=t,asset=a,depth_limit=100,spread=.0004) for a in ASSETS]
        rows=batch(49000)+batch(65000)
        self.assertFalse(list(paired_snapshots(rows)))
        self.assertFalse(list(paired_snapshots(rows+batch(120000))))
        self.assertFalse(list(paired_snapshots(rows+batch(82000)[:-1])))
        slot,first,second,*_=next(paired_snapshots(rows+batch(82000)))
        self.assertEqual((slot,first,second),(0,49000,82000))
