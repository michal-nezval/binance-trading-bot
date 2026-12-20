import unittest

from interest_data import decode

try:
    import numpy as np
except ImportError:
    np=None
else:
    from interest_replay import variants
    from interest_screen import observation
    from exits import Order
    from minute_spot import MINUTE
    from spot_archive import DAY
    from strength_report import interest_pnl


class InterestArchiveTests(unittest.TestCase):
    def parse(self,rows):
        body="create_time,symbol,sum_open_interest,sum_open_interest_value\n"
        body+="".join(f"2024-01-02 01:{m:02}:00,ETHUSDT,{v},7766\n" for m,v in rows)
        return decode(body.encode(),"ETH","2024-01-02")

    def test_only_unique_positive_counts_on_grid(self):
        self.assertEqual(self.parse([(10,25),(5,30),(10,25),(0,15),(15,0),(20,"NaN"),
                                     (21,12),(25,"inf"),(30,-3),(35,"")]),{60:15,65:30})

    def test_wrong_archive(self):
        body=b"create_time,symbol,sum_open_interest\n2024-01-02 00:00:00,ETHUSDT,55\n"
        for pair,day in (("ETH","2024-01-03"),("SOL","2024-01-02")):
            with self.assertRaises(ValueError):
                decode(body,pair,day)


@unittest.skipIf(np is None,"Offline replay requires NumPy")
class InterestReplayTests(unittest.TestCase):
    def test_account_cash_attribution(self):
        ledger=[dict(rule=rule,kind=kind,pnl=x) for rule,kind,x in
                (("filter","impulse",3),("filter","base",99),("original","base",100),("original","extra",-5))]
        accounts={"filter":{"net":.0102},"original":{"net":.0095}}
        self.assertEqual(interest_pnl(ledger,accounts),[3,5,-1])
        with self.assertRaises(ValueError):
            interest_pnl(ledger[:-1],accounts)

    def test_publication_delay(self):
        data={i:100 for i in range(45,76,5)}
        data[70]=99
        data[75]=240
        self.assertEqual(observation(data,67,"before"),(67,45,60,0.,"neutral"))
        for timing,when in (("after5",75),("after10",80)):
            result=observation(data,67,timing)
            self.assertEqual(result[:3],(when,55,70))
            self.assertEqual(result[-1],"down")
            self.assertEqual(result,observation({k:v for k,v in data.items() if k<=70},70,timing))
        data[70]=101
        self.assertEqual(observation(data,67,"after5")[-1],"up")
        del data[65]
        self.assertIsNone(observation(data,67,"after5"))

    def test_market_cutoff(self):
        data={i:100 for i in range(1140,1171,5)}
        self.assertEqual(observation(data,1165,"after5")[0],1170)
        self.assertIsNone(observation(data,1166,"after5"))
        self.assertIsNone(observation(data,1165,"after10"))
        self.assertEqual(observation(data,1170,"before")[0],1170)
        for minute in (64,1171):
            with self.assertRaises(ValueError):
                observation(data,minute,"before")

    def test_skip_removes_only_matching_evening_and_keeps_primary(self):
        def order(day,minute):
            return Order("ETHUSDT",day*DAY+minute*MINUTE,10.,125.,.025)
        primary=order(1,90)
        evening=[order(i,1185) for i in range(3)]
        orders={key:[order(0,75),order(1,75)] for key in
                (("before","all"),("after5","all"),("after5","down"),("after10","down"))}
        plans=dict(variants({primary.time:[primary]},evening,orders,1))
        self.assertEqual([g[0][0] for g in plans["skip"]],[primary.time,evening[2].time])
        self.assertEqual([g[0][0] for g in plans["filter"]],[75*MINUTE,primary.time,evening[2].time])
        self.assertEqual(plans["original"][0][0][0],evening[0].time)
