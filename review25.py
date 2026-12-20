"""Reconcile fills with the earlier account 23 run and evaluate frozen exit forecasts."""
import csv
import json
import math
from pathlib import Path

from exit25 import DAY,MARGIN,fit,predict
from market import stamp
from replay25 import DEST,JOBS
from report import save_csv
from ws_bounce import FRESH,DAYS


def load(path):
    with path.open(encoding='utf-8',newline='') as source:
        return list(csv.DictReader(source))


def audit(orders,prior):
    check=[r for r in prior if r['account']=='account23' and r['variant']=='receipt']
    control=[r for r in orders if r['rule']=='control' and r['day'] in FRESH+DAYS]
    if not check or len(control)!=len(check):
        raise ValueError('Missing reference trades')
    for r,p in zip(control,check):
        if (any(r[k]!=p[c] for k,c in [('day','day'),('asset','asset'),('signal','signal_ms'),
               ('entry','entry_ms'),('decision','exit_signal_ms'),('exit','exit_ms'),('reason','reason')])
            or abs(float(r['net'])-float(p['net_usdt']))>1e-8):
            raise ValueError('Reference ledger mismatch')
    for r in orders:
        if not (1000<=int(r['entry'])-int(r['signal'])<=5000 and
                int(r['exit'])-int(r['decision'])>=1000 and int(r['entry'])<int(r['decision'])):
            raise ValueError('Execution timing error')
    return len(check)


def aggregate(stats,orders):
    table={(r['day'],r['rule']):r for r in stats}
    if len(table)!=len(stats) or len(table)!=len(JOBS)*5:
        raise ValueError('Incomplete table')
    for (day,key),r in table.items():
        fills=[float(x['net']) for x in orders if (x['day'],x['rule'])==(day,key)]
        if (len(fills)!=int(r['trades']) or len(fills)>3 or abs(math.fsum(fills)-float(r['net']))>1e-7
                or int(r['wins'])!=sum(v>0 for v in fills)):
            raise ValueError('Fill mismatch')
    for name,days in [('all6',FRESH+DAYS),('first3',FRESH),('last3',DAYS),('eight_assets',[JOBS[-1][0]])]:
        for rule in ['control','flow','breadth','both','both_late']:
            rows=[table[d,rule] for d in days]
            net=[float(r['net']) for r in rows]
            gain=math.fsum(net)
            delta=[v-float(table[d,'control']['net']) for v,d in zip(net,days)]
            yield [name,rule,sum(int(r['trades']) for r in rows),sum(int(r['wins']) for r in rows),
                   sum(v>0 for v in net),sum(int(r['interruptions']) for r in rows),
                   math.fsum(float(r['gross']) for r in rows),gain,gain-max(net),math.fsum(delta),
                   min(math.fsum(delta)-x for x in delta)]


def evaluate(pairs):
    # Freeze on the first night following the August archive. The same 60-day
    # window and minimum number of hourly groups apply as in the running trial.
    freeze=stamp(FRESH[-1])+DAY
    rows=[(int(r['closed']),json.loads(r['features']),
           (float(r['early'])-float(r['standard']))/float(r['cost'])) for r in pairs
          if freeze-60*DAY<=int(r['closed'])<freeze]
    hours,model=fit(rows,freeze)
    if model is None:
        raise ValueError('Insufficient independent time buckets')
    scored=[]
    for r in pairs:
        if r['day'] not in DAYS:
            continue
        if not freeze<=stamp(r['day'])<=int(r['t'])<int(r['checkpoint'])<int(r['closed']):
            raise ValueError('Overlapping training and evaluation')
        forecast=predict(model,json.loads(r['features']))
        early,normal=float(r['early']),float(r['standard'])
        scored.append([r['day'],r['asset'],r['kind'],r['t'],forecast,early,normal,
                       int(forecast>MARGIN),early-normal if forecast>MARGIN else 0.])
    return len(rows),hours,scored


if __name__=='__main__':
    orders=load(DEST/'orders.csv')
    n=audit(orders,load(Path('reports/websocket/replay/latency/trades.csv')))
    print('Matched control trades',n)
    totals=list(aggregate(load(DEST/'summary.csv'),orders))
    save_csv(DEST/'totals.csv','period rule trades wins positive_days gaps gross net excluding_best delta worst_delta_excluding_one_day',totals)
    for row in totals:
        if row[0] in ('all6','last3'):
            print([round(x,4) if type(x)==float else x for x in row])
    n,hours,scored=evaluate(load(DEST/'pairs.csv'))
    print('Training examples, hours',n,hours)
    save_csv(DEST/'forecasts.csv','day asset kind signal forecast early standard recommended delta',scored)
    for kind in ['sample','entry']:
        subset=[r for r in scored if r[2]==kind]
        print(kind,len(subset),sum(r[-2] for r in subset),sum(r[-1]>0 for r in subset),math.fsum(r[-1] for r in subset))
