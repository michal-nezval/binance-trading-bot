import unittest
import numpy as np
import risk97 as r
import attribution96 as c


class Risk(unittest.TestCase):
    def test_deadline_and_sale(self):
        requests=np.array([0,5,5,5,282,282])
        deadline=np.array([1410,26,25,24,1410,1410])
        px=np.array([0,95,96,98,100,95])
        actual=r.stopped(requests,deadline,px,97)
        np.testing.assert_array_equal(actual,[False,False,True,True,True,False])
        with self.assertRaises(ValueError):
            r.stopped(requests,deadline,px+1,97)

    def test_veto_does_not_substitute_or_look_ahead(self):
        x=np.array([[[1.,2.],[3.,1.],[-1.,-2.]]])
        p=np.array([[[0.,.05],[.049,.5],[.7,.4]]])
        actual,skip=r.veto(x,p)
        np.testing.assert_array_equal(skip,[[True,False,False]])
        np.testing.assert_array_equal(actual,[[[0,0],[3,1],[-1,-2]]])
        np.testing.assert_array_equal(actual[:,:1],r.veto(x[:,:1],p[:,:1])[0])
        with self.assertRaises(ValueError):
            r.veto(x,p*np.nan)

    def test_hour_measured_since_entry(self):
        for age in (5,55,60,65):
            state=np.array([[np.log1p(age)]],np.float32)
            self.assertEqual(c.fixed("hour",161,state)[0]>0,age>=60)
            self.assertTrue(c.fixed("first",161,state)[0]>0)
