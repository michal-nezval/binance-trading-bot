import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

import train95 as training
from train95 import a,data,o
from test_fills93 import market


class Constant:
    def __init__(self,value):
        self.value=value
        self.calibration=a.Calibration(0,0,.4,100)

    def apply(self,x,probabilities):
        return np.full(len(x),self.value),np.full(len(x),.65)


class WalkForward(unittest.TestCase):
    def test_simulation_without_learning(self):
        # Forecast models are replaced by two fixed rules. No fitting on any data.
        n=6
        archive=data.Archive.__new__(data.Archive)
        archive.price=np.ones((n*data.PER_DAY,88),dtype=np.float32)
        archive.levels=np.ones((n*data.PER_DAY,24),dtype=np.float32)
        archive.available=np.arange(n*data.PER_DAY)%2==0
        archive.levels[~archive.available]=np.nan
        archive.risk=np.ones(len(archive.available))
        archive.marks=np.full((n,8,o.N),100.)
        trade=market((1,100,100,0),(6,102,100,1),(1411,99,100,1))
        quote=np.zeros(1440)
        quote[1]=10000
        labels=o.pack(trade,quote)
        archive.outcome=lambda d,k:labels
        seller=[a.Split("sell",slice(0,1),slice(1,2),slice(2,6))]
        buyer=[a.Split("buy",slice(2,3),slice(3,4),slice(4,6))]
        def fake_fit(history,examples,task,arm,fold):
            return Constant(-1 if arm=="price" else 1)
        def idle(*args):
            pass
        with tempfile.TemporaryDirectory() as tmp,patch.object(a,"CACHE",Path(tmp)), \
                patch.object(a,"OUT",Path(tmp)),patch.object(a,"DAYS",a.DAYS[:n]), \
                patch.object(a,"folds",side_effect=lambda kind: seller if kind=="sell" else buyer), \
                patch.object(training.fit,"fit",side_effect=fake_fit):
            paths,record=training.seller(archive,idle)
            self.assertEqual(len(record),2)
            self.assertTrue((paths["price"][:,:,0]<0).all())
            self.assertTrue((paths["book"][:,0::2,0]>0).all())
            self.assertTrue((paths["book"][:,1::2,0]<0).all())
            self.assertTrue((paths["book"][:,:,1:]==0).all())
            training.buyer(archive,paths,idle)
            with np.load(Path(tmp)/"buy.npz",allow_pickle=False) as scores:
                self.assertEqual(set(scores.files),{"days","assets"}|{
                    f"{arm}_{field}" for arm in a.ARMS for field in ("probability","prior","expected")})
                self.assertEqual(scores["book_expected"].shape,(2,o.N,8))
                self.assertTrue((scores["book_expected"][:,:,1::2]==-125).all())
            with np.load(Path(tmp)/"evaluation.npz",allow_pickle=False) as evaluation:
                np.testing.assert_array_equal(evaluation["book"],paths["book"][2:].transpose(0,2,1))
            summary=json.loads((Path(tmp)/"buyer-reliability.json").read_text())
            self.assertIsNone(summary["book"]["at_least_75"]["fraction"])

    def test_training_waits_for_data_checks(self):
        with patch.object(a.ready94,"load",return_value={"state":"waiting"}), \
                patch.object(data,"Archive") as archive:
            with self.assertRaises(ValueError):
                training.run()
            archive.assert_not_called()
