import unittest
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from report import atomic

try:
    import numpy as np
except ImportError:
    np=None

if np is not None:
    from rotation import metrics,ranked,pick
    from rotation_run import split,DAY


class RotationWriteTests(unittest.TestCase):
    def test_temporary_lock_retried_without_truncating_file(self):
        with TemporaryDirectory() as parent:
            path=Path(parent)/"summary.csv"
            path.write_text("before")
            replace=os.replace
            calls=[]
            def substitute(src,dst):
                self.assertEqual(path.read_text(),"before")
                if not calls:
                    calls.append(True)
                    raise PermissionError("locked")
                replace(src,dst)
            with patch("report.os.replace",side_effect=substitute),patch("report.time.sleep"):
                atomic(path,"after")
            self.assertEqual(path.read_text(),"after")
            self.assertEqual(list(path.parent.iterdir()),[path])


@unittest.skipIf(np is None,"Offline replay uses NumPy")
class RotationTests(unittest.TestCase):
    def setUp(self):
        self.names=tuple(f"A{i:02}" for i in range(14))
        a=self.a=np.ones((7,len(self.names),30*96))
        a[1]=1.01
        a[2]=.99
        a[4]=np.arange(114,100,-1)[:,None]
        a[6]=100.

    def test_isolated_burst_cannot_improve_quartile_or_daily_median(self):
        before=metrics(self.a,self.names)
        self.a[4,-1,96]=1e8
        after=metrics(self.a,self.names)
        for field in ("floor","turnover"):
            self.assertEqual(pick(before,field),pick(after,field))
        self.assertNotEqual(before[self.names[-1]]["impact"],after[self.names[-1]]["impact"])

    def test_count_is_not_volume_and_ties_are_stable(self):
        self.a[6,-1]=200.
        values=metrics(self.a,self.names)
        self.assertEqual(ranked(values,"trades")[0],self.names[-1])
        self.assertEqual(ranked(values,"turnover")[0],self.names[0])
        self.assertEqual(pick(values,"trades"),pick(dict(reversed(list(values.items()))),"trades"))

    def test_retain_only_through_twelfth_place(self):
        values=metrics(self.a,self.names)
        old=self.names[:6]+self.names[11:13]
        self.assertEqual(pick(values,"buffer",old),self.names[:7]+(self.names[11],))
        self.assertEqual(pick(values,"buffer"),pick(values,"combined"))

    def test_gaps_apply_to_all_and_future_candles_are_rejected(self):
        self.a[0,0,:96]=np.nan
        self.a[4,-1,:96]=1000000.
        values=metrics(self.a,self.names)
        self.assertEqual(values[self.names[-1]]["turnover"],101*96)
        self.a[0,0,:96*4]=np.nan
        with self.assertRaises(ValueError):
            metrics(self.a,self.names)
        with self.assertRaises(ValueError):
            metrics(np.ones((7,len(self.names),30*96+1)),self.names)

    def test_fixed_mode_uses_preselected_growth_and_shared_schedule(self):
        a=({1:"growth",DAY+3:"later"},{1:True})
        b=({1:"other",DAY+2:"earlier"},{1:True})
        self.assertEqual(split(a,b)[0],{1:"growth",DAY+2:"earlier"})
        with self.assertRaises(ValueError):
            split(a,({DAY+2:"earlier"},{}))
