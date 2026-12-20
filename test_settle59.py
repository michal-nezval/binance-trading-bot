import unittest
import numpy as np
from settle59 import ASSETS,FIELDS,fit_risk,predict_risk,combine,logistic
from review59 import metrics


class Settle(unittest.TestCase):
    def setUp(self):
        self.x = np.zeros((500,len(FIELDS)),float)
        self.x[:,FIELDS.index("asset")] = np.arange(500)%len(ASSETS)
        self.x[:,FIELDS.index("remaining_day")] = np.linspace(1.,.04,500)

    def test_absence_of_events_keeps_finite_probability(self):
        m = fit_risk(self.x,np.zeros(len(self.x)))
        p = predict_risk(self.x,m)
        self.assertTrue(((p>0)&(p<1)).all())
        # The half-count is at zero covariates, not at each asset indicator.
        p0 = logistic(m["beta"][0])
        curvature = (p*(1-p)).sum()+p0*(1-p0)
        self.assertLess((p.sum()+p0-.5)**2,1e-11*curvature)
        clock = fit_risk(self.x,np.zeros(len(self.x)),True)
        np.testing.assert_allclose(predict_risk(self.x,clock),.5/501,atol=1e-8)

    def test_clock_forecast_ignores_asset_volume(self):
        event = np.arange(500)>480
        model = fit_risk(self.x,event,True)
        p = predict_risk(self.x,model)
        self.assertLess(p[0],p[-1])
        self.x[:,FIELDS.index("volume")] = 100.
        self.x[:,FIELDS.index("asset")] = 1.
        np.testing.assert_array_equal(p,predict_risk(self.x,model))

    def test_mixture_and_probability_guards(self):
        np.testing.assert_allclose(combine(np.full(3,10.),np.array([0.,.5,1.]),-100.),[10.,-45.,-100.])
        with self.assertRaises(ValueError):
            combine(np.ones(1),np.array([1.2]),-90.)

    def test_tied_rare_predictions(self):
        p = np.full(100,.01)
        r = np.arange(100)<2
        self.assertEqual(metrics(p,r)[-1],.02)
        p[:1] = .2
        self.assertEqual(metrics(p,r)[-1],1.)


if __name__=="__main__":
    unittest.main()
