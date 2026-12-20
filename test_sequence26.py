import unittest
import numpy as np

from cnn26 import (DECAY, FILTERS, STEPS, WIDTH, fit, forward, gradient, init,
                   normalize, shuffle, windows)
from sequence26 import capture, encode, CHANNELS
from test_book26 import quote, START


class SequenceTests(unittest.TestCase):
    def test_mask_and_no_future(self):
        events = [quote(i,100+i*.01) for i in range(-32,0) if i!=-7]
        events.extend([quote(0),quote(1,1000)])
        data = capture(iter(events),{START:(START,START+100)})[START]
        self.assertEqual(data.shape,(STEPS,len(CHANNELS)))
        self.assertTrue(np.isnan(data[-8]).all())
        self.assertAlmostEqual(data[-1,0],0)
        self.assertAlmostEqual(data[-1,2],.65)
        self.assertLess(data[0,0],0)
        z = normalize(data[None],np.zeros(len(CHANNELS)),np.ones(len(CHANNELS)))
        self.assertTrue(np.isfinite(z).all())
        self.assertTrue((z[0,-8]==0).all())
        self.assertEqual(z[0,-1,-1],1)

    def test_unavailable_quote_and_gaps(self):
        with self.assertRaises(ValueError):
            capture([quote(0)],{START:(START,START+101)})
        with self.assertRaises(ValueError):
            encode([quote(0),quote(0)])
        data = capture([quote(-2),dict(type="gap"),quote(0)],
                       {START:(START,START+100)})[START]
        self.assertTrue(np.isnan(data[:-1]).all())

    def test_shuffle_preserves_latest_and_membership(self):
        a = np.arange(STEPS)[None,:,None]
        shuffled = shuffle(a,[(1793571720000,4)])
        np.testing.assert_array_equal(shuffled[:,-1],a[:,-1])
        np.testing.assert_array_equal(np.sort(shuffled,axis=1),a)
        self.assertFalse(np.array_equal(a,shuffled))

    def test_numerical_gradient(self):
        rng = np.random.default_rng(42)
        x = windows(rng.normal(size=(4,STEPS,3)))
        y = rng.normal(size=4)
        params = init(3*WIDTH,42)
        def loss():
            residual = forward(x,params)[0]-y
            return .5*np.mean(residual**2)+DECAY*.5*sum((params[i]**2).sum() for i in (0,2))
        for param,grad in zip(params,gradient(x,y,params)):
            for idx in np.ndindex(param.shape):
                old = param[idx]
                param[idx] = old+1e-6
                plus = loss()
                param[idx] = old-1e-6
                minus = loss()
                param[idx] = old
                self.assertAlmostEqual(grad[idx],(plus-minus)/2e-6,places=7)

    def test_fit_learns_direction_and_is_repeatable(self):
        trend = np.linspace(-1,1,STEPS)
        x = windows(np.stack([trend,-trend])[:,:,None])
        y = np.array([1.,-1.])
        pred = forward(x,fit(x,y,42))[0]
        np.testing.assert_allclose(pred,forward(x,fit(x,y,42))[0])
        self.assertLess(np.mean((pred-y)**2),.1)
