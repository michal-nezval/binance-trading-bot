import unittest
from unittest.mock import Mock,patch
import numpy as np

import selection95 as s


class Selection(unittest.TestCase):
    def test_compare_retains_misses_and_matches_slots(self):
        x=np.array([[[1.,.2],[-1.,-2.]],[[.5,.9],[-1.,-1.]]])
        net=np.array([[[0.,-2.],[80.,25.]],[[3.,5.],[-5.,-4.]]])
        mask=np.ones_like(net,bool)
        mask[0,0,0]=False
        scores=(x,np.full_like(x,.6),None)
        report=s.compare(scores,net,mask)
        self.assertEqual(report["positive"]["selected"],2.5)
        self.assertEqual(report["positive"]["uniform"],1.5)
        self.assertEqual(report["positive"]["won"],.5)
        self.assertEqual(report["positive_all_books"]["selected"],5.)
        self.assertEqual(report["all"]["slots"],4)
        self.assertEqual(s.compare((-abs(x),scores[1],None),net,mask)["positive"]["slots"],0)

    def test_saved_grid_and_fallback(self):
        a=s.a
        days=("2026-04-01","2026-04-02")
        fold=a.Split(days[0],slice(0,0),slice(0,0),slice(0,2))
        p=np.zeros((2,288,len(s.m.ASSETS),len(a.PRICE)),np.float32)
        p[:,:,:,a.PRICE.index("atr14")]=.125
        b=np.ones((*p.shape[:3],len(a.BOOK)),np.float32)
        b[0,1,2]=np.nan
        def fake(path):
            name=path.stem
            return dict(models={name+"-"+kind+".txt":"sha" for kind in ("regression","binary")},
                        calibration=dict(intercept=0.,slope=1.,prior=.4))
        def booster(model_file):
            book="buy-book" in model_file
            obj=Mock()
            obj.feature_name.return_value=list(a.PRICE+(a.BOOK if book else ()))
            obj.predict.side_effect=lambda x,**kw:np.full(len(x),.55 if book else .25)
            return obj
        scores={}
        for arm in a.ARMS:
            prob=np.where(np.isfinite(b[:,:s.o.N,:,0])&(arm=="book"),.55,.25)
            scores[arm]=(prob*.125*s.o.f.TICKET,prob,np.full_like(prob,.4))
        with patch.object(a,"DAYS",days),patch.object(s.tape,"TEST",days), \
                patch.object(a,"folds",return_value=[fold]),patch.object(s.review,"verify_dates"), \
                patch.object(s.replay.data,"load_inputs",return_value=(p,b)), \
                patch.object(a.ready94,"load",side_effect=fake),patch.object(s.m,"digest",return_value="sha"), \
                patch("lightgbm.Booster",side_effect=booster):
            used,_=s.verify(scores)
            self.assertEqual(int((~used).sum()),1)
            scores["book"][0][0,1,2]=99
            with self.assertRaises(AssertionError):
                s.verify(scores)
