import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from exit25 import MIN_GROUPS,fit,PairedExits
from paper25 import Service,market,veto
from test_ws_paper import quote
from ws_paper import MIN,STEP,DAY,ASSETS


def event(t,price=100,asset='SOL',buy=70):
    return dict(quote(t,price,a=asset),type='book',
                flow=dict(buy=buy,sell=100-buy,last=t,count=20,ready=True,resets=0))


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.service=Service(self.db)
        self.t=DAY*20000+STEP

    def send(self,t,p,asset='SOL',buy=70):
        self.service.apply(event(t,p,asset,buy),t+10)

    def warm(self,buy=70):
        for i in range(-900,1):
            t=self.t+i*1000
            if i%5==0:
                for a in ASSETS:
                    if a!='SOL':
                        self.send(t,100,a)
            self.send(t,101 if i<-120 else 100 if i<0 else 100.25,buy=buy)

    def test_book_vote_can_be_vetoed_by_real_sellers(self):
        self.warm(buy=25)
        self.assertIsNone(self.service.main.state['pending'])
        self.assertTrue(self.service.control.state['pending'])
        self.assertIsNone(self.service.flow.state['pending'])
        self.assertTrue(self.service.breadth.state['pending'])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM journal WHERE action='VETO'").fetchone()[0],1)
        self.send(self.t+2000,100.3,buy=25)
        self.assertIsNotNone(self.service.control.state['pos'])
        self.assertIsNone(self.service.main.state['pos'])
        self.service=Service(self.db)
        self.assertEqual(self.service.flow.state['cash'],10000.)
        self.assertEqual(self.service.breadth.state['cash'],9875.)
        self.assertEqual(self.service.breadth.state,self.service.control.state)

    def test_market_veto_does_not_block_flow_only(self):
        for i in range(-900,1):
            t=self.t+i*1000
            if i%5==0:
                for a in ASSETS:
                    if a!='SOL':
                        self.send(t,100 if i<-30 else 99,a)
            self.send(t,101 if i<-120 else 100 if i<0 else 100.25)
        self.assertEqual([bool(x.state['pending']) for x in self.service.ledgers],[False,True,True,False])
        self.assertEqual(len({x.journal for x in self.service.ledgers}),4)
        self.service.apply(dict(type='gap',reason='test'),self.t+900)
        self.assertTrue(all(x.state['pending'] is None for x in self.service.ledgers))

    def test_market_uses_only_previous_and_fresh_books(self):
        t=self.t
        h={a:[(t-5*MIN,100,.5),(t,99,.5),(t+1,101,.5)] for a in ASSETS}
        self.assertEqual(veto(event(t),market(h,t)),'Společný pokles trhu')
        h.pop('BTC')
        self.assertFalse(market(h,t)['ready'])
        self.assertFalse(market(h,t+6000)['ready'])

    def test_fixed_protection_works_even_with_missing_flow(self):
        self.warm()
        self.send(self.t+2000,100.3)
        for i in (4,6):
            r=event(self.t+i*1000,97.)
            r['flow']['ready']=False
            self.service.apply(r,r['t']+10)
        for trial in self.service.ledgers:
            self.assertEqual(trial.state['exits'],1)
            self.assertLess(trial.state['cash'],10000)
        self.assertEqual(self.service.control.state,self.service.main.state)
        self.assertEqual(self.db.execute("SELECT status FROM exits WHERE kind='entry'").fetchone()[0],'prior_exit')

    def test_restart_persists_both_positions_discards_broken_pairs(self):
        self.warm()
        self.send(self.t+2000,100.3)
        self.service=Service(self.db)
        self.assertTrue(self.service.main.state['pos'])
        self.assertEqual(self.service.control.state,self.service.main.state)
        self.assertEqual(self.db.execute('SELECT DISTINCT status FROM exits').fetchall(),[('restart',)])

    def study(self):
        s=self.service.main.study
        t=self.t
        s.start(event(t),t+10,'sample',{})
        s.weights=[.01]+[0]*7
        def advance(i,p):
            s.advance(event(t+i*1000,p),t+i*1000+10,
                      lambda at:dict(ready=True,btc=0.,median=0.,down=.5))
        advance(2,100)
        advance(302,101)
        return s,advance

    def test_exit_prediction_saved_before_either_outcome_and_waits_for_fill(self):
        s,advance=self.study()
        prediction,early,standard=self.db.execute('SELECT prediction,early,standard FROM exits').fetchone()
        self.assertEqual((prediction,early,standard),(.01,None,None))
        advance(303,101)
        self.assertEqual(s.open['SOL'][0].early.status,'holding')
        advance(304,100.8)
        advance(306,98)
        advance(308,98)
        status,early,standard,details=self.db.execute('SELECT status,early,standard,details FROM exits').fetchone()
        self.assertEqual(status,'done')
        self.assertGreater(early,0)
        self.assertLess(standard,0)
        self.assertEqual(json.loads(details)['early'][-1]['t'],self.t+304000)

    def test_disconnected_pair_never_becomes_a_label(self):
        s,advance=self.study()
        s.gap('SOL')
        advance(304,100.8)
        self.assertEqual(self.db.execute('SELECT status,closed FROM exits').fetchone(),('gap',None))

    def test_equal_hour_weight_and_cutoff(self):
        rows=[(self.t-STEP-i*3600000,[0]*7,.01 if i==1 else 0.) for i in range(1,MIN_GROUPS+1)]
        day=self.t-STEP
        self.assertIsNone(fit(rows[:-1],day)[1])
        self.assertAlmostEqual(fit(rows+[rows[0]]*80,day)[1][0],.01/MIN_GROUPS)
        with self.assertRaises(ValueError):
            fit(rows+[(day,[0]*7,0.)],day)

    def test_version_after_restart(self):
        day=self.t-STEP
        for i in range(1,MIN_GROUPS+1):
            self.db.execute("""INSERT INTO exits(status,closed,features,early,standard,cost)
                        VALUES('done',?,'[0,0,0,0,0,0,0]',1,0,100)""",(day-i*3600000,))
        self.assertTrue(self.service.main.study.nightly(day))
        loaded=PairedExits(self.db)
        self.assertFalse(loaded.nightly(day+1))
        self.assertAlmostEqual(loaded.weights[0],.01)

    def test_report(self):
        from paper25_view import publish
        self.warm()
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)
            self.assertEqual(publish(self.service,self.t+20,path),10000.)
            self.assertNotIn('__DATA__',(path/'paper.html').read_text(encoding='utf-8'))
            for name in ('trades','control','flow','breadth','exits'):
                self.assertTrue((path/(name+'.csv')).exists())
