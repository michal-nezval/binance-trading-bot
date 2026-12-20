import unittest

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from exits import Exit,MARKETS
    from resting import Limits,available,execute


def candle(price,*,high=None,low=None,volume=100000,buy=.5):
    return (price,high or price,low or price,price,volume,price,volume/price,buy*volume)


@unittest.skipIf(np is None,"Minute replay uses NumPy")
class RestingTests(unittest.TestCase):
    def setUp(self):
        self.bars=[candle(100.)]*241
        self.limits=Limits(.01,profit=.02,penetration=0.)
        self.rule=Exit("extra",lead=30)

    def fill(self,limits=None,rule=None):
        return execute(self.bars,100.,250.,1000.,rule or self.rule,limits or self.limits,MARKETS[0])

    def test_fee_and_wait_before_resale(self):
        self.bars[1]=candle(100.,low=98.,high=110.)
        self.bars[2]=candle(105.)
        self.bars[4]=candle(101.)
        curve,(q,p,buy,sell,k,i,reason,left,passive)=self.fill()
        self.assertEqual((k,i,reason,left),(1,4,"limit",0.))
        self.assertAlmostEqual(q,passive)
        self.assertAlmostEqual(buy,250.)
        self.assertAlmostEqual(sell,250*1.02*.999/1.001)
        self.assertAlmostEqual(curve[-1],sell-buy)
        self.assertEqual(curve[0],0.)

    def test_no_touch_fills_and_no_replay_after_expiry(self):
        self.bars[0]=candle(90.)
        self.bars[1]=candle(100.,low=99.)
        self.bars[2]=candle(98.,buy=1.)
        self.bars[120]=candle(98.)
        curve,details=self.fill()
        self.assertEqual(details[6],"expired")
        self.assertFalse(curve.any())
        self.bars[1]=candle(98.)
        self.assertEqual(self.fill()[1][6],"gap")

    def test_stricter_close_and_opposite_volume(self):
        bar=candle(100.,low=98.,volume=10000.,buy=.8)
        self.assertAlmostEqual(available(bar,99,True,self.limits,.02),40/99)
        self.assertEqual(available(bar,99,True,Limits(.01,confirmation=True),.02),0)
        self.assertEqual(available(bar,101,False,self.limits,.02),0)

    def test_partial_target_then_timeout(self):
        self.bars[1]=candle(100.,low=98.)
        self.bars[3]=candle(101.,volume=5000.)
        curve,(q,p,paid,received,k,i,reason,left,passive)=self.fill()
        self.assertGreater(passive,0)
        self.assertLess(passive,q)
        self.assertEqual((reason,i,left),("time",214,0))
        self.assertAlmostEqual(curve[-1],received-paid)

    def test_short_exit_waits_for_completed_minutes(self):
        self.bars[1]=candle(100.,low=98.)
        self.bars[7]=candle(105.)
        _,r=self.fill(Limits(.01,.02,max_hold=5))
        self.assertEqual(r[5:7],(11,"short"))
        self.assertEqual(r[8],0.)
        self.bars[6]=candle(105.)
        _,r=self.fill(Limits(.01,.02,max_hold=5))
        self.assertEqual(r[5:7],(6,"limit"))

    def test_stop_wins_if_intraminute_order_is_unknown(self):
        self.bars[1]=candle(100.,low=98.)
        self.bars[3]=candle(100.,high=105.,low=85.)
        self.bars[4]=candle(80.)
        curve,result=self.fill()
        self.assertEqual(result[5:7],(4,"stop"))
        self.assertEqual(result[8],0.)
        self.assertLess(curve[-1],-40)

    def test_switch_cancels_pending_order_and_closes_existing_one(self):
        policy=Exit("extra",lead=30,switch_signal=15)
        self.bars[16]=candle(98.)
        self.assertEqual(self.fill(rule=policy)[1][6],"expired")
        self.bars[1]=candle(100.,low=98.)
        self.assertEqual(self.fill(rule=policy)[1][5:7],(20,"switch"))

    def test_no_volume_for_exit_is_written_off(self):
        self.bars[1]=candle(100.,low=98.)
        self.bars[2:]=[candle(100.,volume=0.)]*239
        curve,result=self.fill()
        self.assertAlmostEqual(result[7],result[0])
        self.assertAlmostEqual(curve[-1],-250)

    def test_simultaneous_bids_and_end_of_day(self):
        from resting_scan import trade,Account
        from spot_archive import DAY
        from engine import CAPITAL
        bars=[candle(100.)]*61
        bars[1]=candle(100.,low=98.)
        limits=Limits(.01,.02,15)
        pair=(100.,500.,np.array(bars),98.)
        quotes={91:[(0,*pair),(1,*pair)]}
        q,orders=trade(DAY,quotes,limits,MARKETS[0],CAPITAL,{0:0})
        self.assertEqual((q,len(orders)),(91,2))
        account=Account()
        account.apply(DAY,q,orders)
        self.assertAlmostEqual(account.trades[0][4],CAPITAL*.0125)
        self.assertAlmostEqual(account.trades[1][4],CAPITAL*.025)
        self.assertEqual(account.stats(DAY)[:2],[2,1])
        self.assertTrue(all(r[3][-5:]<"23:45" for r in account.trades))

    def test_prior_cap_and_first_filled_quarter(self):
        from resting_scan import trade,windows
        from engine import CAPITAL
        raw=np.tile([100.,100.,100.,100.,1e3,1e5,100.,5e4],(4,1440,1))
        hist=np.tile(np.array([100.,100.,100.,100.,1.5e6,7.5e5])[:,None,None],(1,4,192))
        for q in (3,17):
            raw[0,q*15+4,2]=98.
            hist[2,0,96+q]=98.
        hist[4,0,98]=15000.
        # Start scanning in quarter 3. No earlier window is eligible for a fill.
        quotes=windows(raw,hist)
        self.assertEqual(list(quotes),[3,17])
        self.assertAlmostEqual(quotes[3][0][2],20)
        q,orders=trade(0,quotes,Limits(.01,.02,15),MARKETS[0],CAPITAL,{})
        self.assertEqual(q,3)
        self.assertAlmostEqual(orders[0][2][2],20*1.001)

    def test_reference_excludes_self_and_future(self):
        from resting_relative import anchors
        raw=np.tile([100.,100.,100.,100.,1000.,1e5,100.,5e4],(4,1440,1))
        raw[:,15,3]=[60.,96.,97.,98.]
        raw[:,16:,3]=20.
        times,values,last=anchors(raw,True)
        self.assertEqual(times[0],16)
        self.assertAlmostEqual(values[0,0],97.)
        self.assertAlmostEqual(values[3,0],96.)
        self.assertAlmostEqual(last[0,0],60.)
        self.assertEqual(anchors(raw,False)[1][0,0],100.)

    def test_one_minute_lifetime_after_repricing(self):
        limits=Limits(.01,.02,16)
        bars=self.bars
        bars[14]=candle(100.,low=90.)
        bars[16]=candle(100.,low=90.)
        _,r=execute(bars,100,250,1000,self.rule,limits,MARKETS[0],offset=14)
        self.assertEqual(r[6],"expired")
        bars[15]=candle(97.)
        _,r=execute(bars,100,250,1000,self.rule,limits,MARKETS[0],offset=14)
        self.assertEqual(r[6],"gap")
        _,r=execute(bars,100,250,1000,self.rule,limits,MARKETS[0],offset=14,include_gaps=True)
        self.assertEqual(r[4],15)
        self.assertAlmostEqual(r[1],99.)
