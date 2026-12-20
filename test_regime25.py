import sqlite3
import unittest
from market import STEP
from regime25 import asof,classify
from regime25_replay import Trend
from regime25_review import aggregate,attribution
from test_paper25 import event
from ws_paper import ASSETS,MIN,DAY


class TrendTests(unittest.TestCase):
    def setUp(self):
        self.before={a:100. for a in ASSETS}
        self.t=DAY+STEP

    def moves(self,btc,number):
        after=dict(self.before)
        for a in ASSETS[:number]:
            after[a]=btc
        return classify(self.t,self.before,after)

    def test_trend_needs_btc_and_breadth(self):
        self.assertEqual(self.moves(100.4,6).regime,'up')
        self.assertEqual(self.moves(99.6,6).regime,'down')
        self.assertEqual(self.moves(99.59,5).regime,'side')
        self.assertEqual(self.moves(100.39,8).regime,'side')
        self.assertEqual(self.moves(100.,8).regime,'side')
        no_btc={a:99. if a!='BTC' else 100. for a in ASSETS}
        self.assertEqual(classify(self.t,self.before,no_btc).regime,'side')

    def test_data_errors_are_not_sideways(self):
        with self.assertRaises(ValueError):
            classify(self.t,self.before,dict(self.before,XRP=float('nan')))
        with self.assertRaises(ValueError):
            classify(self.t,self.before,{'BTC':100.})
        with self.assertRaises(KeyError):
            asof({},self.t)

    def test_published_only_after_minute(self):
        states={self.t-STEP:'old',self.t:'fresh',self.t+STEP:'future'}
        self.assertEqual(asof(states,self.t+MIN-1),'old')
        self.assertEqual(asof(states,self.t+MIN),'fresh')
        self.assertEqual(asof(states,self.t+STEP+MIN-1),'fresh')

    def test_filter_veto_and_exit_under_downtrend(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        trial=Trend(db,'veto30',{self.t:self.moves(99.,8)})
        trial.processed=self.t+MIN+10
        trial.request(event(self.t+MIN),{},'test')
        self.assertIsNone(trial.state['pending'])
        self.assertEqual(len(trial.blocks),1)
        trial.buy(event(self.t+MIN))
        for i in [2,4]:
            trial.processed=self.t+MIN+i*1000+10
            trial.decide(event(self.t+MIN+i*1000,97.))
        self.assertEqual(trial.state['exits'],1)
        self.assertLess(trial.state['cash'],10000)

    def test_effect_per_session_includes_no_trade_days(self):
        rows=[]
        for day in ['a','b','c']:
            for arm in ['control','flow30','flow60','veto30','veto60']:
                pnl={'a':3,'b':-1,'c':0}[day] if arm=='flow30' else 0
                rows.append(dict(rule=arm,day=day,net=pnl,trades=int(pnl!=0),
                                 wins=int(pnl>0),interrupted=int(arm=='flow30' and day=='b')))
        report=list(aggregate('all',['a','b','c'],rows,[]))
        self.assertEqual(report[-1][8:],[-2.,1.,-3.,2,-3.])
        self.assertIsNone(list(attribution('all',['a'],[]))[0][-1])
