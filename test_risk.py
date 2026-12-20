import unittest

from risk_policy import DAY, History, after_stop,record_stop,reduced_today


class RiskTests(unittest.TestCase):
    def test_overlap_preserves_day_seven_without_extending_past_renewal(self):
        stops,carry={},{}
        record_stop(stops,carry,"SOL",1)
        self.assertFalse(reduced_today(stops,carry,"SOL",1))
        record_stop(stops,carry,"SOL",8)
        record_stop(stops,carry,"SOL",8)
        self.assertTrue(all(reduced_today(stops,carry,"SOL",d) for d in range(8,16)))
        self.assertFalse(reduced_today(stops,carry,"SOL",16))
        self.assertFalse(reduced_today(stops,carry,"ETH",8))
        record_stop(stops,carry,"SOL",16)
        self.assertFalse(reduced_today(stops,carry,"SOL",16))

    def test_calendar_expiry_and_only_stopped_asset(self):
        h=History()
        h.close(DAY,-.02,["BTC"])
        self.assertEqual(h.size("stopped",8*DAY,"BTC",.35,1,False),.175)
        self.assertEqual(h.size("stopped",9*DAY,"BTC",.35,1,False),.35)
        self.assertEqual(h.size("stopped",2*DAY,"ETH",.2,2,True),.2)
        self.assertFalse(after_stop(1,1))
        self.assertFalse(after_stop(1,None))
        with self.assertRaises(ValueError):
            h.size("stopped",DAY,"BTC",.2,2,True)

    def test_consecutive_losses_require_recent_sessions(self):
        h=History()
        h.close(DAY,-.01,[])
        h.close(6*DAY,-.01,[])
        self.assertEqual(h.size("losses",8*DAY,"BTC",.2,2,True),.1)
        self.assertEqual(h.size("losses",9*DAY,"BTC",.2,2,True),.2)
        h.close(9*DAY,.01,[])
        self.assertFalse(h.losses)

    def test_cooldown_precedes_increase_and_stays_within_cap(self):
        h=History()
        h.close(DAY,.02,["BTC"])
        self.assertEqual(h.size("adaptive",2*DAY,"BTC",.2,2,True),.1)
        self.assertEqual(h.size("adaptive",2*DAY,"ETH",.2,2,True),.3)
        self.assertEqual(h.size("adaptive",3*DAY,"ETH",.2,2,True),.2)
        self.assertEqual(h.size("adaptive",2*DAY,"ETH",.2,2,False),.2)
        with self.assertRaises(ValueError):
            h.close(DAY,.02,[])
