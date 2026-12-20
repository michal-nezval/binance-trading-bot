import unittest

from staging import tranche
from liquidity import sale_quantity, Snapshot
from test_exits import candle, np

if np is not None:
    from exits import Exit, Market, fill


class StagingTests(unittest.TestCase):
    def test_deadlines_and_hysteresis(self):
        self.assertEqual(tranche(5,5,540001),(0,0))
        self.assertEqual(tranche(5,5,540000),(1,4))
        self.assertEqual(tranche(5,0,1800000),(0,4))
        self.assertEqual(tranche(5,5,1700000,4),(1.25,3))
        self.assertEqual(tranche(5,0,120000),(5,1))

    def test_paper_respects_depth_and_starts_even_when_capacity_is_zero(self):
        snap=Snapshot("BTC",0,1,[(99.99,0.)],[(100.01,100)],1500000,0,0,100)
        pos=dict(deadline=1800000,qty=5.)
        self.assertEqual(sale_quantity(pos,snap,0,True),0.)
        snap.bids=[(99.99,100)]
        self.assertAlmostEqual(sale_quantity(pos,snap,60000,True),1.25)
        pos["reason"]="Stop-loss"
        self.assertEqual(sale_quantity(pos,snap,120000,True),5.)


@unittest.skipIf(np is None,"Minute simulation requires NumPy")
class ExecutionTests(unittest.TestCase):
    def run_fill(self,bars,lead=0,hold=210):
        return fill(bars,2000,500,Exit("test",hold=hold,lead=lead),Market("test"))

    def test_live_and_historical_final_minute(self):
        bars=[candle(100)]*601
        self.assertEqual(self.run_fill(bars)[1][4],235)
        self.assertEqual(self.run_fill(bars,30)[1][4],214)
        self.assertEqual(self.run_fill(bars,30,1440)[1][4],574)
        self.assertEqual(self.run_fill(bars[:61])[1][4],55)

    def test_twelve_hour_position_ignores_later_prices_and_depth(self):
        bars=[candle(100)]*1411
        expected,details=self.run_fill(bars,30,690)
        self.assertEqual(details[4:],(694,"time",0.))
        bars[695:]=[candle(300)]*(len(bars)-695)
        marks,changed=self.run_fill(bars,30,690)
        self.assertEqual(details,changed)
        np.testing.assert_array_equal(expected,marks)
        bars[690:720]=[candle(100,0)]*30
        self.assertEqual(self.run_fill(bars,30,690)[1][6],5.)

    def test_use_only_previous_complete_quarter_for_request(self):
        bars=[candle(100)]*241
        # Five units held. One unit of estimated capacity -> start 17 minutes early.
        bars[195:210]=[candle(110,50)]*15
        bars[210:225]=[candle(110,10000)]*15
        marks,d=self.run_fill(bars)
        self.assertEqual(d[4],227)
        self.assertAlmostEqual(d[3],(2*110+3*100)*.999*.9995)
        changed=bars.copy()
        changed[224]=candle(110,0)
        np.testing.assert_array_equal(marks[:224],self.run_fill(changed)[0][:224])

    def test_stop_overrides_started_sale(self):
        bars=[candle(100)]*241
        bars[231]=candle(90)
        self.assertEqual(self.run_fill(bars)[1][4:7],(232,"stop",0.))

    def test_cannot_invent_liquidity(self):
        bars=[candle(100)]*241
        bars[231:]=[candle(100,0)]*10
        marks,d=self.run_fill(bars)
        self.assertEqual((d[3],d[-1]),(0,5))
        self.assertEqual(marks[-1],-d[1])

    def test_deadline_retry_is_volume_limited_and_same_day(self):
        bars=[candle(100)]*300
        bars[231:240]=[candle(100,0)]*9
        bars[240]=candle(100,100)
        retry=Exit("retry",lead=0,grace=15)
        marks,d=fill(bars,2000,500,retry,Market("normal"))
        self.assertEqual((d[4],d[-1]),(241,0))
        self.assertAlmostEqual(marks[-1],500*.999*.9995-d[1])
        marks,d=fill(bars[:241],2000,500,retry,Market("normal"))
        self.assertEqual((d[4],d[-1]),(240,3))
        self.assertAlmostEqual(marks[-1],200*.999*.9995-d[1])
