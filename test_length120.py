import unittest
import numpy as np
import audit120 as audit
import score120 as s
import length120 as t


class LengthTests(unittest.TestCase):
    def test_calendar(self):
        dates={t.LONG:[],t.SHORT:[]}
        folds=list(t.folds())
        for arm,fit,cal,test in folds:
            self.assertEqual(fit.stop+1,cal.start)
            self.assertEqual(cal.stop+1,test.start)
            self.assertEqual(len(t.DAYS[cal]),60)
            dates[arm].extend(t.DAYS[test])
        self.assertEqual(tuple(dates[t.LONG]),t.a.DAYS)
        self.assertEqual(tuple(dates[t.SHORT]),t.CALENDAR)
        self.assertEqual(len(folds),11)
        for long,short in zip(folds[1::2],folds[2::2],strict=True):
            self.assertEqual(long[2:],short[2:])
            self.assertEqual(long[1].stop,short[1].stop)
            self.assertEqual(short[1].start-long[1].start,453)

    def test_aligned_comparisons(self):
        n=len(t.a.DAYS)
        a=np.arange(n)
        b=a[t.u.START:]
        inputs={t.LONG:a,t.SHORT:b,t.RICH:b}
        for name,part in t.WINDOWS.items():
            arms=s.period_inputs(inputs,part)
            self.assertEqual(len(arms),1 if name=="additional" else 3)
            for x in arms.values():
                np.testing.assert_array_equal(x,a[part])

    def test_rank_vs_peers(self):
        scores=np.zeros((3,4,8))
        scores[:,:,2]=.7
        outcomes=np.full_like(scores,-1.)
        outcomes[:,:,2]=2.
        chosen,peers=s.continuous(scores,outcomes)
        np.testing.assert_array_equal(chosen,np.full(3,2.))
        np.testing.assert_array_equal(peers,np.full(3,-1.))

    def test_same_timestamps(self):
        x=np.zeros((2,2,8,3))
        x[0,1,1,2]=.7
        y=np.zeros((2,2,8))
        y[0,1,:2]=[1.,2.]
        y[1,0,0]=10.
        stats=audit.counterfactual({"a":x,"b":x*0},y,np.array([0]),np.array([1]))
        self.assertEqual(stats["a"]["sum"],2.)
        self.assertEqual(stats["b"]["sum"],1.)

    def test_only_shared_days(self):
        row=audit.shared({"a":3,"b":1,"d":8},{"a":1,"b":2,"c":-10})
        self.assertEqual(row["days"],["a","b"])
        self.assertEqual(row["rich_better"],1)
        self.assertEqual(row["gap_without_best_day"],-1)
