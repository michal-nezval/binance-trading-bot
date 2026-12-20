import unittest
try:
    import numpy as np
except ImportError:
    np=None
else:
    from midnight_confirmation import observe,observations,allow,totals
    from midnight_starts import windows,validate,summary
    from exits import Order,Exit
    from market import STEP,stamp
    from spot_archive import DAY,ASSETS


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class ConfirmationTests(unittest.TestCase):
    def setUp(self):
        self.bars=np.full((6,len(ASSETS),18),100.)
        self.bars[5]=60.
        self.j=ASSETS.index("SOL")
        self.bars[3,self.j,-2:]=[97.,98.]

    def test_pressures_and_breadth(self):
        values,flags=observe(self.bars,"SOL")
        self.assertAlmostEqual(values[0],-.03)
        self.assertEqual(flags,{"bounce","demand","recovery"})
        self.bars[5,self.j,-1]=49
        self.bars[3,:5,-1]=102.
        self.assertEqual(observe(self.bars,"SOL")[1],{"absorption","bounce","recovery","breadth"})
        self.bars[4:,self.j,-1]=0.
        self.assertEqual(observe(self.bars,"SOL")[1],{"bounce","recovery","breadth"})
        self.bars[3,self.j,-1]=94.
        self.assertFalse(observe(self.bars,"SOL")[1])
        with self.assertRaises(ValueError):
            observe(self.bars,"ETH")

    def test_entry_candle_unavailable(self):
        t=DAY+STEP
        data=np.full((6,len(ASSETS),110),np.nan)
        data[:,:,79:97]=self.bars
        group=[(t,[Order("SOLUSDT",t,98.,250.,.025)],Exit("extra"))]
        self.assertEqual(dict(observations([group],data,ASSETS,0))[t],observe(self.bars,"SOL"))
        data[:,:,97:]=500.
        self.assertEqual(dict(observations([group],data,ASSETS,0))[t],observe(self.bars,"SOL"))

    def test_buy_only_at_valid_age(self):
        t=10*DAY+STEP
        flags={t:observe(self.bars,"SOL")}
        demand=allow("demand",flags)
        self.assertTrue(demand(t,"extra",None))
        self.assertFalse(demand(t,"extra",8*DAY))
        self.assertTrue(demand(t,"extra",8*DAY-1))
        self.assertFalse(allow("absorption",flags)(t,"extra",7*DAY))
        self.assertTrue(allow("absorption",flags)(t,"extra",4*DAY))
        self.assertFalse(allow("original",flags)(t,"extra",7*DAY))
        with self.assertRaises(ValueError):
            demand(t,"extra",t+STEP)

    def test_losses_versus_wins(self):
        result=totals([[None]*4+[100,x,x/100] for x in (1,1,1,1,-7)])
        self.assertEqual(result[:6],[5,4,500,-3,4,-7])
        self.assertEqual(result[-1],-6)

    def test_calendar_restarts_preserve_leap_day_and_end(self):
        begin,end=stamp("2024-01-01"),stamp("2025-02-01")
        spans=list(windows(begin,end))
        self.assertEqual(len(spans),7)
        self.assertEqual(spans[5],("2024-01",5,begin+5*DAY,stamp("2025-01-06")))
        self.assertEqual(spans[-1][-1],end)
        self.assertEqual(spans[-1][-1]-spans[-1][-2],366*DAY)
        def purchase(d,paid):
            return [d,1,"ETHUSDT",d+" 00:16",d+" 14:15",paid,"time",0.,0.]
        fills=[purchase("2024-01-01",100),purchase("2024-01-07",0),purchase("2024-01-08",110)]
        validate(fills,begin,end)
        with self.assertRaises(ValueError):
            validate(fills+[purchase("2024-01-10",100)],begin,end)
        with self.assertRaises(ValueError):
            validate(fills,begin+DAY,end)

    def test_yearly_stats_distinguish_coverage_and_profit(self):
        a=[None]*5+[.31,.1,.02,-.01,-100,55,43,52,52,35,17,0,180,1,""]
        b=[None]*5+[-.05,.15,-.1,.01,100,51,43,52,51,20,31,2,168,0,""]
        self.assertEqual(summary([a,b]),[2,1,-.05,.13,.31,.15,1,1,1,-.01,0,.01,1,1,1,20,27.5,35])
