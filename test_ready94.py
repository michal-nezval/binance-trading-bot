import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np

import ready94 as r


class Prepare(unittest.TestCase):
    def test_gate_stays_closed_on_wait_or_error(self):
        for state in ("checking","error"):
            jobs=({"state":"running","results":{"minutes":{"state":state}}},
                  {"state":"done"},{"state":"checked"})
            with tempfile.TemporaryDirectory() as tmp,patch.object(r,"OUT",Path(tmp)), \
                    patch.object(r,"load",side_effect=jobs),patch.object(r,"labels") as read:
                if state=="error":
                    with self.assertRaises(ValueError):
                        r.run(False)
                else:
                    self.assertEqual(r.run(False),2)
                read.assert_not_called()
                self.assertFalse((Path(tmp)/"ready.json").exists())

    def test_alignment_and_fallback(self):
        dates=("2025-11-30","2025-12-01")
        t=r.m.stamp(dates[1])+np.arange(288,dtype=np.int64)*r.CLOCK
        x=np.ones((288,8,len(r.book.FIELDS)),np.float32)
        x[17,4]=np.nan
        with tempfile.TemporaryDirectory() as tmp,patch.object(r.m,"DAYS",dates), \
                patch.object(r.book,"ROOT",Path(tmp)),patch.object(r.m,"digest",return_value="test"):
            info=dict(mode="inputs",recovery=r.book.overlay.sources(),digest="test",overlay="test",
                      audit="test",script="test",usable=288*8-1)
            def save():
                np.savez(Path(tmp)/"book.npz",t=t,x=x,assets=r.m.ASSETS,fields=r.book.FIELDS)
            with patch.object(r,"load",return_value=info):
                save()
                self.assertEqual(r.book_inputs(),(2303,287))
                x[17,4,-1]=0.
                save()
                with self.assertRaises(ValueError):
                    r.book_inputs()
                x[17,4,-1]=np.nan
                t[10]+=r.CLOCK
                save()
                with self.assertRaises(ValueError):
                    r.book_inputs()
