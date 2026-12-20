import unittest

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from exits import decode, trigger, fill, simulate, Exit, Market, Order, MINUTE, DAY, STEP


def candle(px,volume=100_000):
    return px,px,px,px,px*volume,px,volume,px*volume/2


@unittest.skipIf(np is None,"Exit research uses NumPy")
class ExitTests(unittest.TestCase):
    def setUp(self):
        self.bars=[candle(100)]*601
        self.market=Market("normal")

    def test_partial_and_flat_prices(self):
        marks,detail=fill(self.bars,2000,500,Exit("time"),self.market)
        qty,paid,buy,sold,i,reason,left=detail
        self.assertAlmostEqual(qty,5.)
        self.assertEqual((buy,i,reason,left),(100,214,"time",0.))
        self.assertAlmostEqual(sold,500*.999*.9995)
        self.assertAlmostEqual(marks[-1],sold-paid)
        self.assertAlmostEqual(marks[-1],marks[214])

    def test_later_exit_cannot_change_earlier_path(self):
        a,b=self.bars.copy(),self.bars.copy()
        b[300:]=[candle(110)]*301
        now=Exit("time")
        later=Exit("day",hold=1440)
        x,_=fill(a,2000,5000,now,self.market)
        y,_=fill(b,2000,5000,now,self.market)
        z,res=fill(b,2000,5000,later,self.market)
        np.testing.assert_array_equal(x,y)
        np.testing.assert_array_equal(y[:300],z[:300])
        self.assertTrue(z[-1]>x[-1])
        self.assertEqual(res[4],574)

    def test_target_known_only_after_close(self):
        self.bars[5]=candle(110)
        self.bars[6]=candle(95)
        marks,detail=fill(self.bars,2000,5000,Exit("target",target=.04),self.market)
        self.assertEqual(detail[4:6],(10,"target"))
        self.assertLess(marks[-1],0)
        self.assertGreater(marks[5],0)

    def test_target_halves_only_once_and_waits_for_closed_minute(self):
        self.bars[5]=candle(101)
        self.bars[6:11]=[candle(102)]*5
        self.bars[11:]=[candle(104)]*590
        sales=[]
        marks,d=fill(self.bars,125,500,Exit("extra",target=.006,scale_out="hold",lead=30),
                     self.market,partial_log=sales)
        self.assertEqual([x[0] for x in sales],list(range(6,11)))
        self.assertAlmostEqual(sum(x[1] for x in sales),d[0]*.5)
        self.assertEqual(d[4:],(214,"time",0.))
        self.assertAlmostEqual(d[3],103*d[0]*.999*.9995)
        self.assertAlmostEqual(marks[-1],d[3]-d[1])

    def test_partial_sale_yields_to_giveback_switch_and_stop(self):
        for rule,px,signal,reason,end in (("giveback",101.9,None,"giveback",13),
                                         ("hold",104,8,"switch",13),
                                         ("hold",90,None,"stop",9)):
            self.bars[5:8]=[candle(104)]*3
            self.bars[8:]=[candle(px)]*593
            sales=[]
            _,d=fill(self.bars,125,500,Exit("extra",target=.006,scale_out=rule,lead=30,
                      switch_signal=signal),self.market,partial_log=sales)
            self.assertEqual([x[0] for x in sales],[6,7,8])
            self.assertEqual(d[4:],(end,reason,0.))
            self.assertAlmostEqual(d[3],d[0]*(.2*104+.8*px)*.999*.9995)

    def test_taker_confirmation_excludes_sale_and_entry_minutes(self):
        for mode,share,partial in (("buyers",.60,True),("buyers",.40,False),
                                   ("absorption",.60,False),("absorption",.40,True)):
            for i in range(2,7):
                b=candle(101 if i==6 else 100)
                self.bars[i]=(*b[:7],share*b[4])
            self.bars[7]=candle(101,1_000_000)
            sales=[]
            fill(self.bars,125,500,Exit("extra",target=.006,lead=30,scale_out=mode),
                 self.market,partial_log=sales)
            self.assertEqual(bool(sales),partial)
        with self.assertRaises(ValueError):
            fill(self.bars,125,500,Exit("extra",scale_out="hold",lead=30),self.market)

    def test_stop_after_entry_low_and_gap(self):
        self.bars[1]=(100,101,91,99,100000,100,1000,50000)
        self.bars[2]=candle(85)
        marks,d=fill(self.bars,2000,5000,Exit("time"),self.market)
        self.assertEqual(d[4:6],(2,"stop"))
        self.assertLess(marks[2],-299)

    def test_partial_profit_uses_previous_quarter_hour_only(self):
        self.bars[14]=candle(110)
        self.bars[15:20]=[candle(106)]*5
        parts=[]
        marks,d=fill(self.bars,2000,5000,Exit("day",hold=1440,trim="profit"),
                     self.market,partial_log=parts)
        self.assertEqual([x[0] for x in parts],list(range(15,20)))
        self.assertAlmostEqual(sum(x[1] for x in parts),d[0]/2)
        self.assertAlmostEqual(d[3],d[0]*103*.999*.9995)
        self.assertAlmostEqual(marks[-1],d[3]-d[1])
        other=self.bars.copy()
        other[15:]=[candle(90)]*586
        m,_=fill(other,2000,5000,Exit("day",hold=1440,trim="profit"),self.market)
        np.testing.assert_array_equal(m[:15],marks[:15])

    def test_stop_cancels_pending_partial_sale(self):
        self.bars[14]=candle(110)
        self.bars[15]=candle(90)
        parts=[]
        _,d=fill(self.bars,2000,5000,Exit("day",hold=1440,trim="profit"),
                 self.market,partial_log=parts)
        self.assertEqual(len(parts),1)
        self.assertEqual(d[4:7],(16,"stop",0.))
        self.assertAlmostEqual(d[3],d[0]*(.1*90+.9*92)*.999*.9995)

    def test_add_uses_one_reserved_amount_and_retains_initial_stop(self):
        self.bars[59]=candle(97)
        self.bars[60]=candle(96)
        self.bars[61]=candle(91)
        parts=[]
        marks,d=fill(self.bars,2000,5000,Exit("day",hold=1440,add="dip"),
                     self.market,partial_log=parts,reserve=500)
        self.assertEqual(len(parts),1)
        self.assertEqual(parts[0][0],60)
        self.assertAlmostEqual(parts[0][-1],-500.)
        self.assertAlmostEqual(d[1],2500.)
        self.assertAlmostEqual(d[0]*d[2]*1.001*1.0005,d[1])
        self.assertEqual(d[4:7],(62,"stop",0.))
        self.assertAlmostEqual(marks[-1],d[3]-2500.)
        self.assertAlmostEqual(marks[59],2000*(97*.999*.9995/(100*1.001*1.0005)-1))

    def test_add_stops_take_precedence_and_execution_volume_caps_size(self):
        self.bars[59]=candle(97)
        self.bars[60]=candle(98,10)
        parts=[]
        policy=Exit("day",hold=1440,add="weak")
        _,d=fill(self.bars,2000,5000,policy,self.market,partial_log=parts,reserve=500)
        self.assertAlmostEqual(parts[0][1],.2)
        self.assertAlmostEqual(d[1],2000+19.6*1.001*1.0005)
        self.bars[59]=candle(90)
        parts.clear()
        _,d=fill(self.bars,2000,5000,policy,self.market,partial_log=parts,reserve=500)
        self.assertFalse(parts)
        self.assertEqual(d[5],"stop")

    def test_guarded_addition_uses_only_extra_budget(self):
        from technicals import guarded_budget
        t=DAY-STEP-600*MINUTE
        group=[(Order(a,t,100,9000,.2),self.bars) for a in ("ETHUSDT","BTCUSDT")]
        for rule in ("fixed","immediate"):
            _,log,_=simulate([(t,group)],Exit("day",hold=1440,add=rule),self.market,budget=guarded_budget)
            self.assertAlmostEqual(sum(x[5] for x in log),4000.)

    def test_writeoff_at_deadline(self):
        self.bars[210:240]=[candle(100,0)]*30
        marks,d=fill(self.bars,2000,5000,Exit("time"),self.market)
        self.assertGreater(d[-1],0)
        self.assertAlmostEqual(marks[240],-2000)
        self.assertAlmostEqual(marks[-1],-2000)

    def test_two_assets_trade_same_day(self):
        t=DAY-STEP-600*MINUTE
        group=[(Order(a,t,100,5000,.2),self.bars) for a in ("ETHUSDT","BTCUSDT")]
        row,trades,results=simulate([(t,group)],Exit("time"),self.market)
        self.assertEqual(row[2:4],[2,1])
        self.assertAlmostEqual(sum(r[-1] for r in trades)/10000,row[4])
        self.assertAlmostEqual(results["1970-01-01"],row[4])

    def test_scaling_preserves_absolute_turnover_and_order_minimum(self):
        t=DAY-STEP-600*MINUTE
        book=[(t,[(Order("BTCUSDT",t,100,500,.2),self.bars)])]
        for capital,expected in ((40,0),(1000,200),(10000,500*1.001*(1+self.market.slip))):
            stats,trades,_=simulate(book,Exit("time"),self.market,capital=capital)
            self.assertAlmostEqual(trades[0][5],expected)
            self.assertAlmostEqual(stats[4],trades[0][-1]/capital)
            self.assertAlmostEqual(stats[6],-stats[4])
        with self.assertRaises(ValueError):
            simulate(book,Exit("time"),self.market,capital=0)

    def test_complete_minutes_and_taker_validation(self):
        t=DAY-STEP-60*MINUTE
        o=Order("BTCUSDT",t,100,500,.2)
        rows=[[k,100,100,100,100,10,k+MINUTE-1,1000,100,5,500] for k in range(t,DAY-STEP+1,MINUTE)]
        self.assertEqual(len(decode(o,rows)),61)
        with self.assertRaises(ValueError):
            decode(o,rows[:-1])
        rows[7][-1]=1100
        with self.assertRaises(ValueError):
            decode(o,rows)

    def test_extension_decides_from_previous_minute(self):
        lose=Exit("losers",hold=1440,extend="negative")
        win=Exit("winners",hold=1440,extend="positive")
        self.bars[210:]=[candle(104)]*391
        # Flat gross at minute 209 is still negative after all costs.
        self.assertEqual(fill(self.bars,2000,5000,lose,self.market)[1][4],574)
        self.assertEqual(fill(self.bars,2000,5000,win,self.market)[1][4],214)
        self.bars[209]=candle(104)
        self.assertEqual(fill(self.bars,2000,5000,lose,self.market)[1][4],214)

    def test_benchmark_periods_and_drawdown(self):
        from benchmark import periods,dd
        from market import stamp
        table={label:(a,b) for label,a,b in periods(stamp("2026-12-18"))}
        self.assertEqual(table["12m"],(stamp("2025-12-18"),stamp("2026-12-18")))
        self.assertEqual(table["2024"][1],table["2025"][0])
        self.assertAlmostEqual(dd([.99,1.2,.9]),.25)
