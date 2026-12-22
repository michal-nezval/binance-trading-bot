import csv
import gzip
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import book94 as q


DAY="2025-11-28"
MIDNIGHT=q.m.stamp(DAY)


def quote():
    return [v for i in range(5) for v in (101+i,2,100-i,3)]


def write(path,start,n,available):
    with gzip.open(path,"wt",newline="") as stream:
        rows=csv.writer(stream)
        rows.writerow(q.b.HEADER)
        for i in range(n):
            cut=start+q.STEP*(i+1)
            if available:
                rows.writerow([cut,"updates","ok",cut-30,cut*1000000-1,*quote()])
            else:
                rows.writerow([cut,"excluded","gap",*([""]*22)])
    return q.m.digest(path)


class BookPredictors(unittest.TestCase):
    def setUp(self):
        self.t=MIDNIGHT+np.arange(25,dtype=np.int64)*q.STEP
        self.levels=np.tile(np.array(quote(),float),(25,1))

    def test_features_use_no_future(self):
        self.levels[10:,::2]*=2
        x=q.predictors(self.t,self.levels)
        self.assertAlmostEqual(x[0,1],.2,places=6)
        self.assertAlmostEqual(x[0,0],10000/100.5,places=4)
        self.assertAlmostEqual(x[10,q.FIELDS.index("mid_move_bp_5m")],10000*np.log(2),places=3)
        self.assertEqual(len(set(q.FIELDS)),24)
        for i in range(1,len(x)):
            np.testing.assert_array_equal(x[:i],q.predictors(self.t[:i],self.levels[:i]))

    def test_missing_is_not_zero(self):
        self.levels[5]=np.nan
        x=q.predictors(self.t,self.levels)
        self.assertTrue(np.isnan(x[5]).all())
        self.assertTrue(np.isfinite(x[6,:len(q.BASE)]).all())
        self.assertTrue(np.isnan(x[6,len(q.BASE):]).all())
        self.assertTrue(np.isnan(x[17,-1]))
        self.assertEqual(x[18,-1],0.)
        # A missing entire cut and a present but unusable cut have the same effect.
        keep=np.arange(len(x))!=5
        np.testing.assert_array_equal(x[keep],q.predictors(self.t[keep],self.levels[keep]))

    def test_clock_and_levels(self):
        t=MIDNIGHT+np.arange(1,577,dtype=np.int64)*q.STEP
        start=MIDNIGHT+q.DAY
        cuts,seq=q.align(t,np.arange(len(t)),start,start+q.DAY)
        self.assertEqual((cuts[0],seq[0],seq[-1]),(start,287,574))
        with self.assertRaises(ValueError):
            q.align(t[288:],np.arange(288),start,start+q.DAY)
        for value in (np.nan,100,102):
            self.levels[2,0]=value
            with self.assertRaises(ValueError):
                q.predictors(self.t,self.levels)

    def test_replacements_bind_time_and_digest(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(q.b,"ROOT",Path(tmp)):
            h=write(Path(tmp)/f"{DAY}-BTCUSDC.csv.gz",MIDNIGHT,288,False)
            path=Path(tmp)/"extra.csv.gz"
            sha=write(path,MIDNIGHT+3600000,12,True)
            edit=(1,12,path,sha)
            merged,add,lost=q.merge(DAY,"BTC",h,[edit])
            self.assertEqual((add,lost),(12,0))
            np.testing.assert_array_equal(np.flatnonzero(np.isfinite(merged[:,0])),np.arange(12,24))
            for edits in ([edit,edit],[(0,12,path,sha)],[(1,12,path,"invalid")]):
                with self.assertRaises(ValueError):
                    q.merge(DAY,"BTC",h,edits)
