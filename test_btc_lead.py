import unittest
from dataclasses import replace

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from btc_lead import detect,rank,replay,STOP
    from btc_lead_audit import pair,summarize
    from btc_lead_account import combine
    from btc_lead_control import remove_impulse
    from btc_lead_delay import calendar
    from exits import Order
    from market import STEP
    from minute_spot import MINUTE
    from daily_policy import SYMBOLS,EVENING


@unittest.skipIf(np is None,"Offline impulse simulation requires NumPy")
class ImpulseTests(unittest.TestCase):
    def setUp(self):
        self.btc=np.tile([100.,100.,100.,100.,500.,50000.,500.,25000.],(1440,1))
        self.btc[64,3]=101.5

    def test_first_signal_requires_hour_plus_five_complete_minutes(self):
        self.assertEqual([(r[0],r[2]) for r in detect(self.btc)],[("price",65)]*2)
        self.btc[60:65,5]=100000
        self.btc[60:65,7]=56000
        picks=list(detect(self.btc))
        self.assertEqual(len(picks),4)
        self.assertEqual(picks[-1][:3],("flow",.01,65))
        self.assertAlmostEqual(picks[-1][4],2)
        self.btc[65:,3]=95
        self.assertEqual(picks,list(detect(self.btc)))
        self.btc[60:65,7]=55000
        self.assertFalse(any(r[0]=="flow" for r in detect(self.btc)))

    def test_rank_ignores_entry_prices(self):
        raw=np.stack([self.btc]*4)
        raw[1,64,3]=99
        self.assertEqual([x[0] for x in rank(raw,65)],[1,0,2,3])
        raw[1,65:,3]=500
        self.assertEqual(rank(raw,65)[0][0],1)
        with self.assertRaises(ValueError):
            rank(raw,STOP+1)

    def test_downside_rule_requires_selling_and_complete_volume(self):
        self.btc[64,3]=98.5
        self.btc[60:65,5]=100000
        self.btc[60:65,7]=44000
        choices=list(detect(self.btc,fall=True))
        self.assertEqual(choices[-1][:3],("flow",.01,65))
        self.assertAlmostEqual(choices[-1][3],-.015)
        self.assertFalse(any(r[2]==65 for r in detect(self.btc)))
        self.btc[60:65,7]=45000
        self.assertFalse(any(r[0]=="flow" for r in detect(self.btc,fall=True)))
        self.btc[3,5]=np.nan
        with self.assertRaises(ValueError):
            list(detect(self.btc,fall=True))

    def test_delay_and_staged_exit_are_included_in_hold(self):
        for mode,hold,delay,last,paid,sold,reason,left,pnl in replay(self.btc,STOP,300):
            self.assertEqual(last,delay+hold+4)
            self.assertEqual(reason,"time")
            self.assertAlmostEqual(paid,250)
            self.assertLess(sold,paid)
            self.assertAlmostEqual(pnl,sold-paid)
            self.assertEqual(left,0)

    def test_reference_tie_replacement_and_no_double_entry(self):
        when=8*STEP
        primary=Order("BTCUSDT",when+STEP,1,100,.10)
        base={primary.time:[primary]}
        evening=Order("XRPUSDT",EVENING+STEP,1,100,.025)
        impulse=Order("ETHUSDT",when-MINUTE,1,100,.025)
        self.assertEqual(combine(base,[evening],[impulse],1),[[(primary.time,[primary],None)]])
        group,=combine(base,[evening],[replace(impulse,time=when-5*MINUTE)],1)
        self.assertEqual(group[0][2].switch_signal,5)
        self.assertEqual(group[1][1],[primary])
        self.assertEqual(list(remove_impulse([group])),[[group[1]]])
        self.assertEqual(list(remove_impulse([group[:1]])),[])
        self.assertEqual(list(remove_impulse(combine({},[evening],[],1)))[0][0][1],[evening])
        self.assertEqual(combine({},[evening],[impulse],1)[0][0][1],[impulse])
        with self.assertRaises(ValueError):
            combine({},[evening],[impulse,impulse],1)

    def test_two_executions_share_one_compounded_day(self):
        result=calendar([("d","impulse",-.02,1),("d","base",.02,1)])
        self.assertAlmostEqual(result["d"],-.0004)

    def test_full_matching_and_skip(self):
        rows=[dict(rule="flow",threshold=.01,decision_utc="2025-01-01 02:00",rank=i+1,
                   asset=symbol,market="normal",hold=30,delay=1,sale_offset=35,paid=200,
                   proceeds=201,reason="time",residual=0,pnl=1) for i,symbol in enumerate(SYMBOLS)]
        _,values=next(pair(rows))
        self.assertEqual(summarize([values],0)[-1],0)
        rows[-1].update(paid=0,proceeds=0,reason="skip",pnl=0)
        _,values=next(pair(rows))
        self.assertIsNone(summarize([values],0)[-1])
        for invalid in (rows[:-1],rows+rows[:1],[dict(rows[0],sale_offset=1),*rows[1:]]):
            with self.assertRaises(ValueError):
                list(pair(invalid))
