import json
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from pathlib import Path
import tempfile

from replay25 import Rolling,context,seconds,trades
from review25 import audit,evaluate
from market import stamp
from ws_paper import MIN,ASSETS


class HistoricalFlow(unittest.TestCase):
    def test_microseconds_and_latency(self):
        f=Rolling([(1000,11,True),(2001000,4,False),(3100000,8,True),
                   (59000000,3,True),(59000001,50,False)],1000)
        row=f.read(60000)
        self.assertEqual((row['buy'],row['sell'],row['count']),(22,4,4))
        self.assertFalse(row['ready'])
        row=f.read(60001)
        self.assertTrue(row['ready'])
        self.assertEqual((row['buy'],row['sell'],row['count']),(11,54,4))
        self.assertFalse(f.read(80000)['ready'])
        with self.assertRaises(ValueError):
            f.read(70000)

    def test_wait_three_seconds(self):
        f=Rolling([(1000000,1,True),(59000000,2,False)],3000)
        self.assertEqual(f.read(61000)['count'],0)
        self.assertEqual(f.read(62000)['sell'],2.)

    def test_breadth_never_uses_unavailable_candle(self):
        prices={a:[100]+[200]*299+[99,500,700] for a in ASSETS}
        t=302000
        self.assertFalse(context({},t-1,0,prices)['ready'])
        self.assertAlmostEqual(context({},t,0,prices)['btc'],-.01)
        self.assertAlmostEqual(context({},t+999,0,prices)['btc'],-.01)
        self.assertAlmostEqual(context({},t+1000,0,prices)['btc'],1.5)

    def test_archive_rejects_bad_trade_sequence_and_incomplete_day(self):
        day='2026-06-01'
        start=stamp(day)*1000
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'data.zip'
            with ZipFile(path,'w') as archive:
                archive.writestr('data.csv',f'1,1,1,2,2,{start},False,True\n3,1,1,4,4,{start+10},True,True\n')
            with patch('replay25.checked',return_value=path):
                with self.assertRaisesRegex(ValueError,'Invalid trade'):
                    list(trades('ADA',day,1))
                with self.assertRaises(ValueError):
                    seconds('BTC',day)

    def test_order_mismatch_is_detected(self):
        r=dict(day='2026-06-01',rule='control',asset='ADA',signal='1000',entry='2100',
               decision='3000',exit='4100',reason='target',net='1')
        p=dict(day=r['day'],account='account23',variant='receipt',asset='ADA',signal_ms='1000',
               entry_ms='2100',exit_signal_ms='3000',exit_ms='4100',reason='target',net_usdt='1')
        self.assertEqual(audit([r],[p]),1)
        with self.assertRaises(ValueError):
            audit([r],[dict(p,exit_ms='4101')])

    def test_frozen_model_does_not_learn_from_test_day(self):
        x=json.dumps([0.]*7)
        train=[dict(day='2026-08-01',closed=stamp('2026-08-01')+i*60*MIN+1000,
                    features=x,early='1',standard='0',cost='100') for i in range(24)]
        t=stamp('2026-09-01')
        trial=dict(day='2026-09-01',t=t,checkpoint=t+5*MIN,closed=t+10*MIN,
                   features=x,early='-1',standard='0',cost='100',kind='entry',asset='ADA')
        n,h,rows=evaluate(train+[trial])
        self.assertEqual((n,h),(24,24))
        self.assertAlmostEqual(rows[0][4],.01)
        self.assertEqual(rows[0][-1],-1.)
        with self.assertRaises(ValueError):
            evaluate(train[:-1]+[trial])
