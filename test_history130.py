import unittest
import score130 as z
from score130 import h,m


class ConfirmationTests(unittest.TestCase):
    def test_calendar(self):
        self.assertEqual(len(h.OLD),453)
        self.assertEqual(h.OLD+tuple(h.c.DAYS),h.DAYS)
        self.assertEqual(len(set(h.DAYS)),965)
        self.assertEqual(m.stamp(h.c.DAYS[0])-m.stamp(h.OLD[-1]),86400000)

    def test_archive_coverage(self):
        day=h.OLD[0]
        rows=[dict(day=day,lag="BNB",front="SOL",repeat="0"),
              dict(day=day,lag="BNB",front="ADA",repeat="1"),
              dict(day=h.a.DAYS[0],lag="SOL",front="ADA",repeat="1")]
        self.assertEqual(h.jobs(rows),[(day,"ADA"),(day,"BNB")])

    def test_symbol_changes(self):
        rows=[dict(minute=20,lag="BNB",front="SOL"),dict(minute=80,lag="ADA",front="DOGE")]
        repeat=list(h.repeat.repeated(rows))
        self.assertEqual(z.signals(rows,"lag").sum(),2)
        self.assertEqual(z.signals(repeat,"lag")[16,m.ASSETS.index("ADA")],1)
        self.assertEqual(z.signals(repeat,"front")[16,m.ASSETS.index("DOGE")],1)
        self.assertEqual(z.signals(repeat,"lag").sum(),1)

    def test_risk(self):
        rec=dict(net=1.,active_days=30,halt="",residual=0)
        self.assertTrue(z.eligible(rec))
        for key,value in (("net",0.),("active_days",29),("halt","inventory"),("residual",1)):
            self.assertFalse(z.eligible(dict(rec,**{key:value})))
