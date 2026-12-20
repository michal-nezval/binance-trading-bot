from unittest import TestCase

import numpy as np

from cycle26 import age, EVENTS, DAY
from drift26 import HOUR, monitor, metrics, classify
from drift26_review import assess


class CycleMonitor(TestCase):
    def test_halving_uses_previous_complete_day(self):
        self.assertIsNone(age(EVENTS[0]))
        for t in EVENTS:
            self.assertEqual(age(t+DAY),1)
        for a,b in zip(EVENTS,EVENTS[1:]):
            self.assertEqual(age(b),(b-a)//DAY)

    def test_only_complete_hours_and_known_outcomes(self):
        now = 120*HOUR+100
        def entry(t,s="done"):
            return (dict(closed=t,status=s,cost=100,pnl=1),dict(mean=0,trees=.012))
        entries = [entry(24*HOUR-1),entry(24*HOUR),entry(96*HOUR-1),entry(96*HOUR),
                   entry(120*HOUR),entry(now+1),entry(97*HOUR,"gap"),entry(None,"holding")]
        summary = monitor(entries,now,["trees"])["rows"][0]
        self.assertEqual(summary["state"],"waiting")
        self.assertEqual(summary["recent"]["n"],1)
        self.assertEqual(summary["prior"]["n"],2)
        self.assertAlmostEqual(summary["recent"]["bias"],20)
        self.assertAlmostEqual(summary["recent"]["ratio"],.2)

    def test_relative_warning_coverage_and_zero_reference(self):
        old = metrics(144,36,144,144,0)
        self.assertEqual(classify(old,metrics(48,12,100,48,0)),"warning")
        self.assertEqual(classify(old,metrics(48,12,100,100,0)),"observing")
        self.assertEqual(classify(old,metrics(48,11,100,48,0)),"waiting")
        self.assertEqual(classify(old,metrics(48,12,100,0,0)),"waiting")

    def test_synthetic_shift(self):
        sample = np.tile([60.,15.,6000.,6000.,0.],(7,1))
        self.assertEqual(assess(sample),(4,0))
        self.assertEqual(assess(sample,50),(4,4))
