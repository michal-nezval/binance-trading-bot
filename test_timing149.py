import unittest
import numpy as np
import timing149 as tr
import score149 as s


class Timing(unittest.TestCase):
    def panel(self):
        x=np.ones((1440,8,8))
        x[:,:,:4]=100.
        x[:,:,4]=2000
        x[:,:,5]=200000
        x[:,:,7]=100000
        x[19,1,2:4]=94.
        return x

    def test_features_use_only_closed_minutes(self):
        x=self.panel()
        expected=tr.features(x[:20],1)
        x[20:]=np.nan
        drop,z=tr.features(x[:20],1)
        self.assertAlmostEqual(drop,.06)
        np.testing.assert_array_equal(expected[1],z)
        with self.assertRaises(ValueError):
            tr.features(x[:19],1)

    def test_proxy_protective_order_has_sale_delay(self):
        x=self.panel()[:,1]
        x[20,3]=96.
        x[21,5]=180000.
        x[21,7]=90000.
        x[22,5]=188000.
        book=tr.p.proxy.minutes(x)
        self.assertAlmostEqual(tr.outcome(book,20,0),500*(.94*tr.SELL/tr.BUY-1))
        self.assertAlmostEqual(tr.outcome(book,20,1),500*(100/90*tr.SELL/tr.BUY-1))

    def test_no_fill_and_partial(self):
        x=self.panel()[:,1]
        x[20,7]=10000.
        x[21,7]=0.
        book=tr.p.proxy.minutes(x)
        self.assertAlmostEqual(tr.outcome(book,20,0),75*(tr.SELL-tr.BUY))
        self.assertEqual(tr.outcome(book,20,1),0.)

    def test_decide_without_outcomes(self):
        for delta,prob,a,b in ((0,.5,"standard","standard"),(-.01,.8,"standard","early"),
                                (.01,.2,"early","standard")):
            row=dict(delta=delta,prob=prob)
            self.assertEqual((s.choose("delta",row),s.choose("prob",row)),(a,b))

    def test_training_rejects_test_date(self):
        with self.assertRaises(ValueError):
            tr.fit([("2024-04-01",20,"ETH",.04,*np.ones(len(tr.NAMES)),1.,2.)])

    def test_diagnostics_handle_miss(self):
        rows=[("x","d",20,"ETH",.01,.55,2.,None,"ten","",.1),
              ("x","e",20,"ETH",.01,.51,None,None,"","",0.)]
        v=s.diagnostics(rows,{"base":.5})
        self.assertEqual((v["early_empty"],v["wait_empty"],v["correct_early"],v["wrong_early"]),(1,2,1,0))
