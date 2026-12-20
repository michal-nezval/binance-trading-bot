import unittest
from dataclasses import replace
from retry_depth import potential
from test_liquidity import quote

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from daily_retry import primary
    from engine import Costs
    from exits import Exit,Market,Order,fill
    from retry_audit import cash_returns


class DepthCheckTests(unittest.TestCase):
    def setUp(self):
        self.first=quote(1)
        self.first.time=12000
        self.first.bids=[(99.99,10)]
        self.second=quote(2)
        self.second.time=70000
        self.batch=[(13000,self.first),(71000,self.second)]

    def test_limit_reduces_additional_buy_and_blocks_small_residuals(self):
        tag,buy,cap,extra=potential(0,self.batch,250.)
        self.assertEqual(tag,"possible")
        self.assertAlmostEqual(buy+extra,250.)
        self.assertEqual(cap,250.)
        self.assertEqual(potential(0,self.batch,105.)[0],"no_room")
        self.first.volume=30000.
        self.assertEqual(potential(0,self.batch,250.)[0],"no_room")

    def test_missed_and_stale_books_never_create_retries(self):
        self.assertEqual(potential(0,self.batch[1:],250.)[0],"missing_first")
        self.second.time=59000
        self.assertEqual(potential(0,self.batch,250.)[0],"missing_second")
        self.second.time=70000
        self.second.update_id=1
        self.assertEqual(potential(0,self.batch,250.)[0],"missing_second")
        self.second.update_id=2
        self.second.bids=[(80.,200)]
        self.assertEqual(potential(0,self.batch,250.)[0],"stop")


@unittest.skipIf(np is None,"Historical retry requires NumPy")
class RetryTests(unittest.TestCase):
    def setUp(self):
        self.bars=np.tile([100.,100.,100.,100.,50000.,100.,500.,25000.],(241,1))
        self.bars[0,6]=50.
        self.policy=Exit("time",lead=30,retry=True)
        self.mode=Market("first",delay=0)
        self.log=[]

    def trade(self,limit=250.,capacity=500.):
        return fill(self.bars,limit,capacity,self.policy,self.mode,partial_log=self.log)

    def test_only_remaining_allocation_and_same_pre_retry_marks(self):
        marks,details=self.trade()
        self.assertAlmostEqual(details[1],250.)
        self.assertEqual(len(self.log),1)
        self.assertEqual(self.log[0][0],1)
        self.assertAlmostEqual(-self.log[0][2],250-100*Costs().buy)
        self.assertAlmostEqual(marks[0],100*(Costs().sell-Costs().buy))
        self.assertAlmostEqual(marks[-1],details[3]-details[1])

    def test_capacity_and_minimum(self):
        self.assertAlmostEqual(self.trade(capacity=180.)[1][1],180*Costs().buy)
        self.log.clear()
        self.assertAlmostEqual(self.trade(capacity=109.)[1][1],100*Costs().buy)
        self.assertFalse(self.log)
        self.bars[0,6]=0.
        self.assertEqual(self.trade()[1][5],"skip")
        self.assertFalse(self.log)

    def test_stop_overrides_retry(self):
        self.bars[0,2]=91.
        self.assertEqual(self.trade()[1][5],"stop")
        self.assertFalse(self.log)

    def test_second_buy_never_loosens_stop(self):
        self.bars[1,2]=self.bars[1,5]=95.
        self.bars[2,2]=91.
        _,details=self.trade()
        self.assertLess(details[2],100.)
        self.assertEqual(details[5],"stop")
        self.assertEqual(details[4],3)

    def test_ledger_timestamps_and_late_order(self):
        with self.assertRaises(ValueError):
            fill(self.bars,250.,500.,self.policy,Market("late"))
        with self.assertRaises(ValueError):
            fill(self.bars,250.,500.,replace(self.policy,target=.006),self.mode)
        groups=[(900000,[(Order("SOLUSDT",900000,100.,500.,.025),self.bars)])]
        primary(True,self.log)(groups,Exit("time",lead=30),Market("normal"))
        self.assertEqual(self.log[0][:3],("SOLUSDT",900000,960000))

    def test_audit_rejects_unmatched_or_duplicate_retry(self):
        trade=dict(day="2023-02-01",paid=200,pnl=10,extra="0",pair="BTCUSDT",
                   entry_utc="2023-02-01 10:00",residual=0)
        summary=dict(retries=1,spent=50,active=1,wins=1,net=.001)
        retries={(trade["pair"],trade["entry_utc"]):50.}
        self.assertEqual(cash_returns([trade],summary,retries),{trade["day"]:.001})
        for rows in ([trade,trade],[dict(trade,paid=50)],[dict(trade,extra="1")]):
            with self.assertRaises(ValueError):
                cash_returns(rows,summary,retries)
