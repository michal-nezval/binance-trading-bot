"""Verify session ledgers before reporting effects on positions and full portfolios."""
from math import fsum,isclose
import numpy as np

from exit25_replay import BASE,NEW,RULES,DEST
from review25 import load,DEST as ORIGINAL
from learner24 import dump
from report import save_csv,atomic
from pathlib import Path

ARMS=('control','flow','late',*RULES)


def verify(day,rows,orders,pairs,prior):
    if len(rows)!=len(ARMS) or set(r['rule'] for r in rows)!=set(ARMS):
        raise ValueError('Missing variant')
    if any(r['day']!=day or r['rule'] not in ARMS for r in rows+orders+pairs):
        raise ValueError('Unexpected day or rule')
    for r in rows:
        arm=r['rule']
        trades=[x for x in orders if x['rule']==arm]
        if (len(trades)!=int(r['trades']) or len(trades)>3 or
                sum(int(x['gap']) for x in trades)!=int(r['interrupted']) or
                sum(float(x['net'])>0 for x in trades)!=int(r['wins']) or
                not isclose(fsum(float(x['net']) for x in trades),float(r['net']),abs_tol=1e-8)):
            raise ValueError('Ledger mismatch')
        last=0
        for x in trades:
            signal,buy,decision,sell=map(int,(x['signal'],x['entry'],x['decision'],x['exit']))
            if (signal<last+1800000 or not 1000<=buy-signal<=5000 or buy>=decision or sell-decision<1000
                    or not isclose(float(x['net']),float(x['proceeds'])-float(x['cost']),abs_tol=1e-8)):
                raise ValueError('Invalid order')
            last=sell
        if day in BASE and arm in ('control','flow'):
            old=[x for x in prior if x['day']==day and x['rule']==arm]
            if trades!=old:
                raise ValueError('Original historical fills changed')
    reference={(r['asset'],r['entry']):r for r in orders if r['rule']=='flow'}
    if len(pairs)!=len(reference)*len(RULES):
        raise ValueError('Missing paired observation')
    seen=set()
    for p in pairs:
        key=p['asset'],p['entry']
        r=reference[key]
        if ((key,p['rule']) in seen or p['rule'] not in RULES or
            p['normal_exit']!=r['exit'] or p['normal_reason']!=r['reason'] or p['gap']!=r['gap'] or
            not int(p['entry'])<int(p['other_exit'])<=int(r['exit']) or
            not isclose(float(p['normal']),float(r['net']),abs_tol=1e-8) or
            not isclose(float(p['alternate'])-float(p['normal']),float(p['delta']),abs_tol=1e-8)):
            raise ValueError('Paired comparison mismatch')
        seen.add((key,p['rule']))


def summary(label,days,rows):
    by={(r['day'],r['rule']):r for r in rows}
    for k in ARMS:
        group=[by[d,k] for d in days]
        values=[float(r['net']) for r in group]
        delta=[float(by[d,k]['net'])-float(by[d,'flow']['net']) for d in days]
        total=fsum(values)
        yield [label,k,sum(int(r['trades']) for r in group),sum(int(r['wins']) for r in group),
               sum(v>0 for v in values),sum(int(r['interrupted']) for r in group),total,
               total-max(values),min(values),fsum(delta),fsum(delta)-max(delta)]


def matched(label,days,pairs):
    for k in RULES:
        all_rows=[p for p in pairs if p['rule']==k and p['day'] in days]
        rows=[p for p in all_rows if p['gap']=='0']
        winners=[p for p in rows if float(p['normal'])>0]
        losers=[p for p in rows if float(p['normal'])<0]
        yield [label,k,len(rows),len(all_rows)-len(rows),sum(p['normal_exit']!=p['other_exit'] for p in rows),
               sum(float(p['delta'])>1e-8 for p in rows),sum(float(p['delta'])<-1e-8 for p in rows),
               len(winners),sum(float(p['alternate'])<=0 for p in winners),
               len(losers),sum(float(p['alternate'])>0 for p in losers),
               fsum(float(p['delta']) for p in winners),fsum(float(p['delta']) for p in losers),
               fsum(float(p['delta']) for p in rows)]


def diagnose(forecasts):
    for group in ('all','entry'):
        selected=[r for r in forecasts if group=='all' or r['kind']==group]
        p=np.array([float(r['forecast']) for r in selected])
        delta=np.array([float(r['early'])-float(r['standard']) for r in selected])
        yield [group,len(p),p.min(),np.median(p),p.max(),int(sum(p>0)),int(sum(p>.001)),
               int(sum(delta>0)),float(delta.mean()),np.corrcoef(p,delta)[0,1]]


def main():
    rows,pairs=[],[]
    prior=load(ORIGINAL/'orders.csv')
    for day in sorted(BASE+NEW):
        daily,orders,matched_rows=[load(DEST/f'{day}-{name}.csv') for name in ('daily','orders','matched')]
        verify(day,daily,orders,matched_rows,prior)
        rows.extend(daily)
        pairs.extend(matched_rows)
    stats,changes=[],[]
    for label,days in [('base',BASE),('new',NEW),('all',BASE+NEW)]:
        stats.extend(summary(label,days,rows))
        changes.extend(matched(label,days,pairs))
    for name,header,data in [
            ('totals','period rule trades wins positive_days gaps net without_best worst_day delta_vs_flow delta_without_best_improvement',stats),
            ('paired','period rule complete gaps earlier improved worse winners winners_lost losses losses_recovered delta_winners delta_losses delta',changes),
            ('prediction_check','group n min_forecast median_forecast max_forecast positive above_margin helped avg_difference_usdt correlation',
             list(diagnose(load(ORIGINAL/'forecasts.csv'))))]:
        save_csv(DEST/(name+'.csv'),header,data)
        for row in data:
            print(*[round(v,5) if isinstance(v,float) else v for v in row])
    model=load(DEST/'prediction_check.csv')
    payload=dict(stats=load(DEST/'totals.csv'),matched=load(DEST/'paired.csv'),pairs=pairs,
                 daily=rows,groups={'base':BASE,'new':NEW,'all':sorted(BASE+NEW)},model=model)
    html=Path(__file__).with_name('exit25_review.html').read_text(encoding='utf-8')
    atomic(DEST/'index.html',html.replace('__DATA__',dump(payload).replace('<',r'\u003c')))


if __name__=='__main__':
    main()
