import unittest
from bid_book import quote_window
from depth_study import MINUTE
from liquidity import Snapshot
from bid_attribution import split

try:
    import numpy as np
except ImportError:
    np=None
else:
    from evening_bid import choose,execute,DEADLINE
    from bid_replay import caps,costs
    from exits import MARKETS,Exit,fill
    from engine import Costs


class BidBookTests(unittest.TestCase):
    def test_equal_spend_breakdown(self):
        def row(paid,qty,sold):
            return dict(pair="ETHUSDT",day="2025-03-16",paid=paid,qty=qty,sold=sold,pnl=sold-paid)
        old=row(100,10,110)
        budget,entry,sale,size,total=split(old,row(50,6,60))
        for actual,expected in zip((budget,entry,sale,size,total),(50,11,-6,-5,0)):
            self.assertAlmostEqual(actual,expected)
        self.assertEqual(split(old,row(0,0,0)),(0,0,0,-10,-10))

    def books(self):
        def quote(k):
            px=99.80 if k==6 else 100.
            return Snapshot("ETH",k*MINUTE,k,[(px-.01,500.)],[(px+.01,500.)],
                            3_000_000.,1_500_000.,100,px)
        return [(i*MINUTE,quote(i)) for i in range(1,13)]

    def test_require_complete_fresh_books(self):
        books=self.books()
        self.assertEqual(quote_window(0,books)[0:2],["through",6])
        self.assertEqual(quote_window(0,books[:-1])[0],"gap")
        books[1][1].update_id=1
        self.assertEqual(quote_window(0,books)[0],"stale")

    def test_arrival_gap_and_capacity(self):
        books=self.books()
        books[1][1].asks=[(99.8,500.)]
        self.assertEqual(quote_window(0,books)[:2],["arrival",12])
        books[0][1].volume=5000.
        self.assertEqual(quote_window(0,books)[0],"capacity")


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class EveningBidTests(unittest.TestCase):
    def setUp(self):
        self.b=np.tile([100.,100.,100.,100.,100000.,100.,1000.,50000.],(241,1))
        self.market=MARKETS[0]
        self.policy=Exit("extra",lead=30,target=.006)

    def test_deadline_and_submission_delay(self):
        self.b[[0,1,11,12],2]=99.
        self.assertEqual(choose(self.b,self.market,"near"),(DEADLINE,None,"expired"))
        curve,details,minute,_=execute(self.b,125.,500.,self.policy,self.market,"near")
        self.assertEqual(minute,12)
        self.assertAlmostEqual(details[1],125.)
        self.assertTrue((curve[:12]==0).all())
        self.b[10,2]=99.
        self.assertEqual(choose(self.b,self.market,"near")[0],10)

    def test_gap_and_opposing_flow(self):
        self.b[2,0]=self.b[2,2]=99.
        self.assertEqual(choose(self.b,self.market,"near"),(12,None,"gap"))
        self.b[2,0]=100.
        self.b[2,7]=100000.
        self.assertEqual(choose(self.b,self.market,"near"),(12,None,"expired"))
        self.b[2,7]=99000.
        _,details,minute,route=execute(self.b,125.,500.,self.policy,self.market,"near")
        self.assertEqual((minute,route),(2,"passive"))
        self.assertAlmostEqual(details[1],20.*(1+Costs().fee))
        self.assertAlmostEqual(details[2],99.95)
        self.assertAlmostEqual(details[3],details[0]*100*Costs().sell)
        self.assertEqual(choose(self.b,self.market,"strict"),(12,None,"expired"))
        self.b[2,3]=99.
        self.assertEqual(choose(self.b,self.market,"strict")[0],2)

    def test_equivalence_and_switch(self):
        expected,details=fill(self.b,125.,500.,self.policy,self.market)
        actual,obs,_,_=execute(self.b,125.,500.,self.policy,self.market,"original")
        self.assertEqual(obs,details)
        np.testing.assert_array_equal(expected,actual)
        _,details,_,_=execute(self.b,125.,500.,Exit("extra",lead=30,target=.006,switch_signal=15),
                              self.market,"far")
        self.assertEqual(details[4:7],(20,"switch",0.))
        with self.assertRaises(ValueError):
            execute(self.b,125.,500.,Exit("extra",switch_signal=12),self.market,"near")

    def test_no_profit_from_buy_candle_high(self):
        self.b[3,1:3]=110.,98.
        _,details,k,_=execute(self.b,125.,500.,self.policy,self.market,"near")
        self.assertEqual((k,details[5]),(3,"time"))
        self.assertLess(details[3],details[1])
        self.b[3,2]=88.
        _,details,k,_=execute(self.b,125.,500.,self.policy,self.market,"near")
        self.assertEqual(details[4:7],(4,"stop",0.))

    def test_second_sell_turnover_only(self):
        ticks=np.tile([100.,100.,100.,100.,1000.,100.,10.,600.],(540,1))
        ticks[0,2]=99.7
        ticks[1,:4]=99.8
        ticks[1,4:6]=998.,99.8
        self.b[2:11,4:]=[60000.,100.,600.,36000.]
        self.b[2,2]=99.7
        self.b[2,4]=59998.
        touch,below=caps(ticks,self.b)
        self.assertEqual((touch[0],below[0]),(798.,398.))
        self.assertEqual(choose(self.b,self.market,"far",touch)[0],2)
        self.assertEqual(choose(self.b,self.market,"far",below)[0],12)
        with self.assertRaises(ValueError):
            choose(self.b,self.market,"far",())
        ticks[0,7]=0.
        with self.assertRaises(ValueError):
            caps(ticks,self.b)

    def test_reconciled_costs_keep_sale_slip(self):
        c=Costs()
        sales=101*c.sell
        rows=[["normal","far",day,"ETHUSDT",route,3,1.,100.,paid,sales,sales-paid,"time",214]
              for day,route,paid in (("2022-01-01","passive",100*(1+c.fee)),
                                     ("2022-01-02","expired",100*c.buy))]
        info=costs(rows,self.market,"far")
        self.assertAlmostEqual(info[5],2.)
        self.assertAlmostEqual(info[7],(100+2*101)*c.slip)
        self.assertAlmostEqual(info[8],sales*2-info[4])
        rows[0][8]=100*c.buy
        with self.assertRaises(ValueError):
            costs(rows,self.market,"far")
