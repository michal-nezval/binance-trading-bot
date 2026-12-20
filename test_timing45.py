import unittest
import numpy as np
from timing45 import LAST,ASSETS,FIELDS,BTC,NAMES,inputs,exclusive
from review45 import controls
from pressure46 import features
from attribution44 import SPAN
from block47 import performance
from futures46 import decode
from io import BytesIO
from hashlib import sha256
from zipfile import ZipFile,ZIP_DEFLATED
from market import stamp


class Timing(unittest.TestCase):
    def test_only_btc_eligible(self):
        x = np.zeros((2,LAST))
        x[0,0],x[0,1] = -1.,10.
        p = exclusive(x)
        np.testing.assert_array_equal(p[:,:,BTC],x)
        self.assertEqual(np.count_nonzero(p),2)
        self.assertEqual(np.count_nonzero(p.max(2)>0),1)
        x[0,0] = np.nan
        with self.assertRaises(ValueError):
            exclusive(x)

    def test_volatility_floor_and_market_median(self):
        x = np.zeros((2,LAST,len(ASSETS),len(FIELDS)))
        x[0,2,BTC,FIELDS.index("atr14")] = .002
        x[0,2,:,FIELDS.index("r15")] = np.arange(len(ASSETS))
        v,s = inputs(x)
        self.assertEqual(s[0,2],20)
        self.assertEqual(s[0,1],10)
        self.assertEqual(v[0,2,NAMES.index("median_r15")],3.5)
        self.assertEqual(np.count_nonzero(v[:,3:]),0)

    def test_controls_cannot_see_today(self):
        y = np.arange(SPAN+2,dtype=float)[:,None]
        same,matched = controls(y,np.ones_like(y))
        self.assertEqual(same[0,0],13.5)
        self.assertEqual(matched[0,0],24.)
        y[SPAN:] = 1e6
        scale = np.ones_like(y)
        scale[7:14] = 2.
        scale[SPAN] = 2.
        same,matched = controls(y,scale)
        self.assertEqual(same[0,0],13.5)
        self.assertEqual(matched[0,0],10.)


class Pressure(unittest.TestCase):
    def test_external_archive_header_hash_and_clock(self):
        start = stamp("2025-02-01")
        filename = "BTCUSDT-1m-2025-02"
        def pack(skip=-1):
            body = BytesIO()
            raw = "open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_quote_volume,ignore\n"
            raw += "".join(f"{start+i*60000},100,101,99,100,2,{start+i*60000+59999},200,2,1,100,0\n"
                           for i in range(28*1440) if i!=skip)
            with ZipFile(body,"w",ZIP_DEFLATED) as z:
                z.writestr(filename+".csv",raw)
            data = body.getvalue()
            return data,(sha256(data).hexdigest()+"  "+filename+".zip").encode()
        data,checksum = pack()
        series,_ = decode("2025-02",data,checksum)
        self.assertEqual(series.shape,(40320,8))
        with self.assertRaises(ValueError):
            decode("2025-02",data+b"x",checksum)
        with self.assertRaises(ValueError):
            decode("2025-02",*pack(38000))

    def test_delay_and_causality(self):
        spot = np.tile([100.,10.,5.],(130,1))
        perp = np.tile([101.,20.,16.],(130,1))
        t = np.array([[62,77,92]])
        x,ok = features(perp,spot,t)
        self.assertTrue(ok.all())
        np.testing.assert_allclose(x[0,0,:6],[10000*np.log(1.01),0.,0.,.8,.3,np.log(2)],rtol=1e-6)
        perp[61:,:] = [150.,100.,1.]
        changed,_ = features(perp,spot,t)
        np.testing.assert_array_equal(changed[0,0],x[0,0])
        self.assertFalse(np.array_equal(changed[0,1],x[0,1]))
        perp[60,0] = 99.
        newer,_ = features(perp,spot,t)
        self.assertLess(newer[0,0,0],0.)

    def test_missing_data_blocks_exact_window(self):
        spot = np.tile([100.,10.,5.],(130,1))
        perp = spot.copy()
        perp[0,1:] = 0.
        x,valid = features(perp,spot,np.array([[62,63]]))
        self.assertFalse(valid[0,0])
        self.assertTrue(valid[0,1])
        self.assertEqual(np.count_nonzero(x[0,0]),0)
        spot[61,1:] = 0
        self.assertFalse(features(perp,spot,np.array([63]))[1][0])
        with self.assertRaises(ValueError):
            features(perp,spot,np.array([61]))


class CostForecast(unittest.TestCase):
    def test_observed_cost_is_the_delayed_round_trip(self):
        records = [["BTC",0,15,20,30,22,21],["ETH",1,22,24,30,23,21]]
        self.assertEqual(performance(records),[2,22,8,1.5,2])
        self.assertEqual(performance([]),[0,None,None,None,None])


if __name__=="__main__":
    unittest.main()
