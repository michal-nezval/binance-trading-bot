import unittest
import numpy as np
import long122 as l
import score122 as q
import archives122 as src


class LongerMinuteTests(unittest.TestCase):
    def test_calendar(self):
        dates=[]
        for train,cal,test in l.folds():
            self.assertEqual(train.start,0)
            self.assertEqual(train.stop+1,cal.start)
            self.assertEqual(cal.stop-cal.start,60)
            self.assertEqual(cal.stop+1,test.start)
            dates.extend(l.DAYS[test])
        self.assertEqual(dates,list(l.HISTORY))
        self.assertEqual(len(set(dates)),810)
        self.assertEqual(l.BOUNDARY,271)
        self.assertEqual(dates[271:],list(l.a.DAYS))

    def test_request_only_eligible_leaders(self):
        x=np.zeros((l.BOUNDARY+1,2,8,3))
        x[0,0,:4,1:]=.60
        x[0,1,:4,1]=.61
        x[0,1,6,1]=.71
        x[1,0,:3,1]=.7
        x[-1,:,:,:]=.99
        self.assertEqual(src.requests(x),sorted((l.HISTORY[0],l.m.ASSETS[i]) for i in (0,6)))

    def test_first_signal_per_day(self):
        p=np.zeros((2,3,8))
        y=np.zeros((2,3,8,1))
        p[0,1:,:4]=.61
        p[0,1,2]=.66
        y[0,1,2,0]=.01
        y[0,2,:,0]=-.99
        result=q.early(slice(0,2),p,y)
        self.assertEqual((result["days"],result["slots"],result["cleared"]),(1,2,1))
        self.assertAlmostEqual(result["first_mean_bp"],100.)

    def test_same_control_dates(self):
        days=np.arange(len(l.a.DAYS))
        data={l.LONG:days,l.t.LONG:days,l.q.M:days[l.u.START:],l.q.RICH:days[l.u.START:]}
        for k,sl in l.t.WINDOWS.items():
            group=q.dayscores(k,sl,data)
            self.assertEqual(len(group),2 if k=="additional" else 4)
            for x in group.values():
                np.testing.assert_array_equal(x,days[sl])
