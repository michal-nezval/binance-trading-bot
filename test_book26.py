import unittest
from copy import deepcopy

from book26 import Flow, CHECK, simulate, weak
from review_book26 import audit, scenarios
from ws_paper import MIN


START = 60*MIN


def quote(seconds, price=100., pressure=.65):
    t = START+seconds*1000
    levels = [(price-i*.01,100.) for i in range(20)]
    return dict(type="book",t=t,id=t,asset="ADA",received=t+100,
                bid=price,ask=price+.01,bids=levels[:5],asks=[(price+.01,100.)],
                buyers=10000*pressure,sellers=10000*(1-pressure),support_bids=levels)


def flow():
    f = Flow.__new__(Flow)
    f.times = [(START+290000)*1000]
    f.values = [(100,99.9,True)]
    return f


def single(events):
    row = dict(day="1970-01-01",signal=START,asset="ADA",status="outside")
    simulate([row],events,flow())
    return row


class Book26(unittest.TestCase):
    def test_publication_delay(self):
        f = flow()
        f.times = [1000000,2000000,2000001]
        f.values = [(10,100,False),(30,99,True),(500,100,False)]
        self.assertAlmostEqual(f.at(5000),.25)
        self.assertIsNone(f.at(2000))

    def test_exit_conditions(self):
        def flag(p=.4, b=.45, initial=.6, price=99.9):
            return weak({"price":100},quote(1,price),initial,p,b)
        self.assertTrue(flag())
        self.assertFalse(flag(initial=.3))
        self.assertFalse(flag(price=100))
        self.assertFalse(flag(b=.5))
        self.assertFalse(flag(p=None))

    def test_identical_entry_and_later_book_for_sale(self):
        r = single(quote(i,99.8,.35) if i>=301 else quote(i)
                   for i in range(-60,3610))
        self.assertEqual(r["status"],"done")
        self.assertEqual(r["weak"],1)
        self.assertEqual(r["entry"],START+1000)
        self.assertEqual(r["checkpoint"],r["entry"]+CHECK)
        self.assertEqual(r["early_exit"],r["checkpoint"]+1000)
        self.assertEqual(r["exit"],r["entry"]+60*MIN+1000)
        self.assertAlmostEqual(r["net"],r["early_net"])
        audit([r])
        bad = deepcopy(r)
        bad["early_exit"] -= 1
        with self.assertRaises(ValueError):
            audit([bad])
        with self.assertRaises(ValueError):
            audit([r,r])

    def test_prior_stop_is_not_counted_as_an_early_intervention(self):
        r = single(quote(i,98 if i>=50 else 100) for i in range(-60,400))
        self.assertEqual(r["exit"],START+51000)
        self.assertEqual(r["weak"],0)
        self.assertEqual(r["early_exit"],r["exit"])
        self.assertEqual(r["early_net"],r["net"])

    def test_lost_books_invalidate_both_paths(self):
        r = single(quote(i) for i in range(-60,3610) if not 360<=i<=370)
        self.assertEqual(r["status"],"gap")
        self.assertNotIn("early_net",r)

    def test_no_replacement_for_rejected_signal(self):
        row = dict(net=1,early_net=-2,weak=1,support="faded")
        self.assertEqual(scenarios(row),(1,-2,-2,0,0))
        row.update(weak=0,support="held")
        self.assertEqual(scenarios(row),(1,-2,1,1,1))
