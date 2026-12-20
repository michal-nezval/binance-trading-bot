import unittest

from confirmation import measure

try:
    import numpy as np
except ImportError:
    np=None


class ConfirmationTests(unittest.TestCase):
    def test_strict_rules_and_history_gap(self):
        ev=measure([(2,1),(1,2)],[1]*8,.5)
        self.assertTrue(ev.accepts("original"))
        for rule in ("volume","breadth","both","flow"):
            self.assertFalse(ev.accepts(rule))
        ev=measure([(1,2),(1,2)],[float("nan")]+[1]*6+[2],1.2)
        self.assertFalse(ev.accepts("volume"))
        self.assertTrue(ev.accepts("breadth"))
        self.assertTrue(ev.accepts("flow"))

    @unittest.skipIf(np is None,"Offline replay uses NumPy")
    def test_only_completed_days_and_qualified_leaders(self):
        from breadth import qualify, compose, DAY, STEP
        from regime import Regime
        from exits import Order
        d=8*DAY
        a=np.ones((6,2,9*96))
        a[4,0,7*96:8*96]=1.01
        states={d:Regime(.08,.14,("BTC","ETH"))}
        def choices():
            return qualify(a,("BTC","ETH"),0,states)[0]["volume"]
        allowed=choices()
        self.assertEqual(allowed,{d:["BTC"]})
        a[:,:,8*96:]*=1000
        self.assertEqual(allowed,choices())
        t=d+STEP
        leaders=[(t,[(Order(s+"USDT",t,1,100,.2),[]) for s in ("BTC","ETH")])]
        rev=[(t+STEP,[])]
        batches,overrides=compose(rev,leaders,allowed,.2)
        self.assertEqual([o.pair for o,b in batches[0][1]],["BTCUSDT"])
        self.assertEqual(len(batches),1)
        self.assertEqual(overrides[t].hold,1440)
        self.assertEqual(compose(rev,leaders,{},.2),(rev,{}))
        self.assertEqual(compose(rev,[],allowed,.2),([],{}))
