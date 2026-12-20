import unittest
from datetime import date

try:
    import numpy as np
except ImportError:
    np=None
else:
    from daily_policy import EVENING
    from exits import Exit
    from minute_spot import MINUTE
    from spot_archive import DAY
    from weekly_confirmation import filter_plan,recheck
    from weekly_opportunity import accept,contributions
    from weekly_opportunity_audit import verify_schedule,paired


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class OpportunityTests(unittest.TestCase):
    def test_six_day_fallback_and_three_day_signal(self):
        self.assertTrue(accept(2*DAY,"impulse",None))
        self.assertFalse(accept(2*DAY,"impulse",0))
        self.assertTrue(accept(3*DAY,"impulse",0))
        self.assertFalse(accept(5*DAY,"extra",0))
        self.assertTrue(accept(6*DAY,"extra",0))
        self.assertAlmostEqual(contributions([("d","impulse",.1,1),("e","impulse",-.1,1)])[5],-.01)

    def test_recheck_does_not_peek_at_execution_candle(self):
        obs={"gap":.01,"beta":1.}
        btc=[100.,100.,101.,101.,float("nan")]
        asset=[100.,100.5,102.,101.,float("nan")]
        first=recheck(obs,btc,asset,1,1)
        self.assertEqual(first[0],{"price":True,"remaining":False})
        self.assertEqual(recheck(obs,btc,asset,1,3)[0],{"price":False,"remaining":True})
        asset[2:]=[50.,50.,50.]
        self.assertEqual(recheck(obs,btc,asset,1,1),first)
        with self.assertRaises(ValueError):
            recheck(obs,btc,asset,1,4)

    def test_cancellation_keeps_primary_and_never_arms_past_signal(self):
        primary=(EVENING+60*MINUTE,[],None)
        fallback={0:[(EVENING+15*MINUTE,[],Exit("extra")),primary]}
        for t in (EVENING-3*MINUTE,EVENING):
            group=[(t,[],Exit("impulse")),primary]
            flags={(t,3):({"price":False},[])}
            self.assertEqual(filter_plan([group],flags,"price",3,fallback),
                             [fallback[0] if t<EVENING else [primary]])
            self.assertEqual(filter_plan([group],flags,"original",3,fallback),[group])

    def test_audit_checks_trigger_and_week_pairs(self):
        signal={date(2025,1,2):{"decision_utc":"2025-01-02 18:20","asset":"ETH"}}
        event=dict(day="2025-01-02",entry_utc="2025-01-02 18:21",last_sale_utc="2025-01-02 19:21",
                   residual=0,paid=125,pair="ETHUSDT",kind="impulse")
        verify_schedule([event],signal,"asset",1)
        with self.assertRaises(ValueError):
            verify_schedule([event],signal,"asset",3)
        self.assertEqual(paired({"x":-.1,"y":0.},{"x":.1,"y":0.})[:2],[1,0])
        with self.assertRaises(ValueError):
            paired({"x":1.},{"y":1.})
