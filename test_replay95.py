import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import replay95 as r
import review95
import run95
from test_fills93 import market


class Compare(unittest.TestCase):
    def test_wait_for_both_audits(self):
        self.assertFalse(run95.ready("waiting","done"))
        self.assertFalse(run95.ready("ready","running"))
        self.assertTrue(run95.ready("ready","done"))
        for states in (("ready","paused"),("ready","failed"),("error","done")):
            with self.assertRaises(ValueError):
                run95.ready(*states)

    def test_refuse_training_on_bad_inputs(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(r.a,"OUT",Path(tmp)), \
                patch.object(r.a.ready94,"load",side_effect=[{"state":"ready"},{"state":"done"}]), \
                patch.object(r.a,"verified",side_effect=ValueError("Bad evidence")), \
                patch.object(r.train95,"run") as train:
            with self.assertRaisesRegex(ValueError,"Bad evidence"):
                run95.run()
            train.assert_not_called()
            self.assertEqual(json.loads((Path(tmp)/"run.json").read_text())["stage"],"stopped")

    def test_fit_chronology(self):
        fold=r.a.folds("buy")[0]
        row=dict(task="buy",arm="book",start=fold.start,fit=1,calibration={"support":2},
                 fit_last=r.a.DAYS[fold.fit.stop-1],
                 calibration_first=r.a.DAYS[fold.calibration.start],
                 calibration_last=r.a.DAYS[fold.calibration.stop-1])
        review95.verify_dates(row,fold,"buy","book")
        for field in ("fit_last","calibration_first","calibration_last"):
            with self.subTest(field=field),self.assertRaises(ValueError):
                review95.verify_dates({**row,field:fold.start},fold,"buy","book")

    def test_paired_blocks(self):
        x=np.ones(70)
        summary=r.perf.bootstrap(x,x)
        self.assertEqual(summary["vs_price"],dict(net=0,low=0,high=0))
        self.assertEqual(summary["vs_cash"],dict(net=70,low=70,high=70))
        with self.assertRaises(ValueError):
            r.perf.bootstrap(x,x[:-1])
        self.assertAlmostEqual(r.perf.annualized(500.,365),5)

    def test_no_trades_cannot_pass(self):
        accounts={}
        for arm,scenario in r.KEYS:
            for kind in ("standard","ex3","unhalted"):
                skip=r.tape.TEST[:3] if kind=="ex3" else ()
                account=r.q.Account(arm,scenario,excluded=skip)
                account.daily=dict.fromkeys(r.tape.TEST,0.)
                accounts[arm,scenario,kind]=account
        summary=r.perf.compare(accounts)
        self.assertFalse(summary["eligible_for_forward_test"])
        self.assertEqual(summary["scenarios"]["normal"]["arms"]["book"]["submitted"]["observations"],0)

    def test_full_portfolio_plumbing(self):
        days=r.tape.TEST[:30]
        quotes=market((1,100,300,0),(3,100,300,0),(6,101,300,1),(8,102,300,1))
        scores={}
        for arm in r.a.ARMS:
            expected=np.zeros((len(days),r.o.N,8))
            expected[:,0,0]=1.
            if arm=="book":
                expected[::2,0,0]=0
            scores[arm]=(expected,np.full_like(expected,.7),np.full_like(expected,.4))
        records={r.tape.path(d,"BTC").name:() for d in days}
        def fake(*args):
            return (np.array([.01]),np.array([.62]),np.array([.5]))
        with tempfile.TemporaryDirectory() as tmp,patch.object(r.tape,"TEST",days),patch.object(r.perf,"TEST",days), \
                patch.object(r,"seller_models",return_value={}),patch.object(r,"OUT",Path(tmp)), \
                patch.object(r.tape,"read",return_value=quotes),patch.object(r.fit,"predict",side_effect=fake):
            accounts=r.simulate(None,records,scores,lambda *args:None)
            self.assertEqual(len(accounts),18)
            self.assertEqual(len(accounts["book","normal","ex3"].orders),12)
            self.assertEqual(len(accounts["price","normal","standard"].ledger),30)
            report=r.perf.compare(accounts)
            json.dumps(report,allow_nan=False)
            self.assertFalse(report["eligible_for_forward_test"])
            self.assertEqual(report["scenarios"]["normal"]["arms"]["book"]["reached_sales"]["observations"],15)
            hashes=r.ledgers(accounts)
            self.assertEqual(len(hashes),4)
            report["files"]=hashes
            self.assertEqual(review95.balance(json.loads(json.dumps(report)),scores),
                             sum(len(acc.ledger) for acc in accounts.values()))
            report["scenarios"]["normal"]["arms"]["book"]["ex3"]["fees"]+=1
            with self.assertRaises(ValueError):
                review95.balance(report,scores)
            with (Path(tmp)/"trades.csv").open(newline="") as src:
                first=next(csv.DictReader(src))
                self.assertEqual(first["reason"],"model")
                self.assertEqual(first["minute"],"0")
                self.assertGreater(float(first["net"]),0)
