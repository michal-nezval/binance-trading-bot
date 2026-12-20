"""Verify exact original executions, causal labels and day-level comparisons."""
import math
from pathlib import Path

from archive25 import REGIME_CHECK
from exit25_replay import DEST as PRIOR
from learner24 import dump
from market import STEP,stamp
from regime25 import STATES
from regime25_replay import DEST,ARMS,KNOWN
from report import save_csv,atomic
from review25 import load
from ws_paper import MIN


def audit(day,summary,orders,states,old=None):
    if set(x['rule'] for x in summary)!=set(ARMS) or len(summary)!=len(ARMS):
        raise ValueError('Incomplete variants')
    if any(x['day']!=day for x in orders+summary+states):
        raise ValueError('Unexpected day')
    if len({(x['books'],x['gaps']) for x in summary})!=1 or int(summary[0]['books'])<=0:
        raise ValueError('Unequal feed')
    if [int(s['boundary']) for s in states]!=[stamp(day)+i*STEP for i in range(96)]:
        raise ValueError('Incomplete quarter hours')
    timeline={s['boundary']:s for s in states}
    for s in states:
        rising,falling,change=int(s['rising']),int(s['falling']),float(s['btc'])
        if min(rising,falling)<0 or rising+falling>8 or not math.isfinite(change):
            raise ValueError('Bad direction')
        label='up' if rising>=6 and change>=.004-1e-12 else 'down' if falling>=6 and change<=-.004+1e-12 else 'side'
        if label!=s['regime']:
            raise ValueError('Wrong regime')
    if any(x['rule'] not in ARMS for x in orders):
        raise ValueError('Invalid trade arm')
    for r in summary:
        rule=r['rule']
        fills=[x for x in orders if x['rule']==rule]
        if (len(fills)!=int(r['trades']) or len(fills)>3 or
                sum(int(x['gap']) for x in fills)!=int(r['interrupted']) or
                sum(float(x['net'])>0 for x in fills)!=int(r['wins']) or
                not math.isclose(math.fsum(float(x['net']) for x in fills),float(r['net']),abs_tol=1e-8)):
            raise ValueError('Account does not reconcile')
        prev=0
        for x in fills:
            sig,entry,decision,end=map(int,(x['signal'],x['entry'],x['decision'],x['exit']))
            if (not 1000<=entry-sig<=5000 or decision<=entry or end-decision<1000 or
                    sig-prev<30*MIN or not math.isclose(float(x['net']),float(x['proceeds'])-float(x['cost']),abs_tol=1e-8)):
                raise ValueError('Invalid fill')
            prev=end
            cutoff=(sig-MIN)//STEP*STEP
            if (x['boundary']!=str(cutoff) or any(timeline[str(cutoff)][k]!=x[k] for k in ('btc','regime','rising','falling'))
                    or (rule.startswith('veto') and x['regime']=='down')):
                raise ValueError('Bad signal cutoff or veto')
        prior={'flow30':'30m','flow60':'flow','control':'control'}.get(rule)
        if old is not None and prior:
            reference=[o for o in old if o['rule']==prior]
            if len(fills)!=len(reference) or any(x[k]!=v for x,o in zip(fills,reference) for k,v in o.items() if k!='rule'):
                raise ValueError('Previous historical results changed')


def aggregate(name,days,summary,orders):
    grid={(x['day'],x['rule']):x for x in summary}
    for rule in ARMS:
        group=[grid[d,rule] for d in days]
        values=[float(g['net']) for g in group]
        ref=rule.replace('veto','flow')
        diffs=[v-float(grid[d,ref]['net']) for v,d in zip(values,days)]
        clean=[d for d in days if not int(grid[d,rule]['interrupted']) and not int(grid[d,ref]['interrupted'])]
        yield [name,rule,sum(int(x['trades']) for x in group),sum(int(x['wins']) for x in group),
               sum(v>0 for v in values),sum(int(x['interrupted']) for x in group),
               math.fsum(values),math.fsum(values)-max(values),math.fsum(diffs),
               math.fsum(diffs)-min(diffs),math.fsum(diffs)-max(diffs),len(clean),
               math.fsum(diff for d,diff in zip(days,diffs) if d in clean)]


def attribution(name,days,orders):
    for rule in ('flow60','flow30'):
        for regime in STATES:
            sample=[r for r in orders if r['rule']==rule and r['day'] in days and r['regime']==regime]
            gain=[float(r['net']) for r in sample]
            yield [name,rule,regime,len(sample),sum(v>0 for v in gain),math.fsum(gain),
                   math.fsum(gain)/len(gain) if gain else None]


def main():
    summary,orders=[],[]
    periods={'known':KNOWN,'check':REGIME_CHECK,'all':sorted(KNOWN+REGIME_CHECK)}
    for day in periods['all']:
        runs,fills,states=[load(DEST/f'{day}-{name}.csv') for name in ('daily','orders','states')]
        audit(day,runs,fills,states,load(PRIOR/f'{day}-orders.csv') if day in KNOWN else None)
        summary.extend(runs)
        orders.extend(fills)
    stats=[r for name,days in periods.items() for r in aggregate(name,days,summary,orders)]
    labels=[r for name,days in periods.items() for r in attribution(name,days,orders)]
    save_csv(DEST/'totals.csv','period rule trades wins positive_days gaps net without_best delta delta_excluding_worst_effect delta_excluding_best_effect clean_days clean_delta',stats)
    save_csv(DEST/'by_regime.csv','period rule regime trades wins net avg',labels)
    for r in stats+labels:
        print(*[round(v,5) if isinstance(v,float) else v for v in r])
    data=dict(totals=load(DEST/'totals.csv'),groups=load(DEST/'by_regime.csv'),daily=summary,
              periods=periods,orders=orders)
    template=Path(__file__).with_name('regime25_review.html').read_text(encoding='utf-8')
    atomic(DEST/'index.html',template.replace('__DATA__',dump(data).replace('<',r'\u003c')))


if __name__=='__main__':
    main()
