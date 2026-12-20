import unittest
from dataclasses import replace

try:
    import numpy as np
except ImportError:
    np=None
else:
    from midnight_costs import costs,sale_capacity
    from engine import Costs
    from exits import MARKETS,Exit,Order,fill
    from midnight_clock import isolated
    from evening_bid import choose


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class MidnightCostTests(unittest.TestCase):
    def setUp(self):
        self.b=np.tile([100.,100.,100.,100.,100000.,100.,1000.,50000.],(1411,1))
        self.p=Exit("extra",hold=1440,lead=30,target=.006)
        self.m=MARKETS[0]

    def trade(self,strict=False):
        pieces=[]
        marks,detail=fill(self.b,125.,1000.,self.p,self.m,partial_log=pieces,
                          resting_sell=sale_capacity(self.b,self.m,strict))
        self.assertAlmostEqual(marks[-1],detail[3]-detail[1])
        return detail,pieces

    def test_waits_until_two_minutes_after_entry_and_needs_opposing_volume(self):
        self.b[1:4,1]=101.
        self.b[3,7]=0.
        self.b[5,1]=100.6
        self.b[6,1]=101.
        detail,pieces=self.trade()
        self.assertEqual(detail[4:6],(6,"limit"))
        self.assertEqual(len(pieces),1)
        self.assertAlmostEqual(detail[3],detail[0]*100.6*(1-Costs().fee))
        self.assertEqual(self.trade(True)[0][5],"time")
        self.b[6,3]=100.9
        self.assertEqual(self.trade(True)[0][5],"limit")

    def test_no_assumption_about_stop_target_order_within_one_minute(self):
        self.b[3,1:3]=101.,90.
        detail,pieces=self.trade()
        self.assertEqual(pieces,[])
        self.assertEqual(detail[4:6],(4,"stop"))
        self.assertLess(detail[3],detail[1])

    def test_partial_limit_and_primary_switch(self):
        self.p=replace(self.p,switch_signal=15)
        self.b[6,1]=101.
        self.b[6,7]=1000.
        self.b[16:,1]=101.
        detail,pieces=self.trade()
        self.assertEqual(detail[5:],("switch",0.))
        self.assertEqual(len(pieces),1)
        self.assertAlmostEqual(pieces[0][1]*100.6,self.m.participation*1000.)
        buy,sale,gross,fee,slip,pnl=costs(detail[1],detail[3],False,pieces[0][2],Costs())
        self.assertAlmostEqual(gross,sale-buy)
        self.assertAlmostEqual(pnl,gross-fee-slip)
        self.assertAlmostEqual(slip,(buy+100.*(detail[0]-pieces[0][1]))*Costs().slip)

    def test_two_passive_fills_still_pay_fees(self):
        self.b[2,2]=99.
        self.b[4,1]=101.
        k,bid,route=choose(self.b,self.m,"far")
        self.assertEqual((k,route),(2,"passive"))
        _,d=fill(self.b,125.,1000.,replace(self.p,entry_wait=1),self.m,resting_buy=bid,
                 resting_sell=sale_capacity(self.b,self.m,False))
        self.assertEqual(d[4:6],(4,"limit"))
        _,_,gross,fee,slip,pnl=costs(d[1],d[3],True,d[3],Costs())
        self.assertGreater(fee,0.)
        self.assertAlmostEqual(slip,0.)
        self.assertAlmostEqual(gross-fee,pnl)
        with self.assertRaises(ValueError):
            costs(100.,101.,False,102.,Costs())

    def test_clock_uses_its_own_volume_and_does_not_cross_next_signal(self):
        order=Order("SOLUSDT",900000,100.,1000.,.025)
        p=replace(self.p,switch_signal=15)
        self.b[12,6]=0.
        self.assertEqual(isolated(self.b,order,p,self.m,12),(0.,0.,"skip"))
        paid,_,reason=isolated(self.b,order,p,self.m,13)
        self.assertAlmostEqual(paid,125.)
        self.assertEqual(reason,"switch")
        for k in (0,15):
            with self.assertRaises(ValueError):
                isolated(self.b,order,p,self.m,k)
