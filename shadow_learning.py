"""Offline daily feedback from settled optional purchases. No live accounts or network."""
import math
from pathlib import Path

import numpy as np

from entry_learn import inputs,results,INPUTS,START,TIMES,SYMBOLS
from market import utc
from regime_test import SPLIT,LAST
from report import save_csv
from spot_archive import DAY

OUT=Path("reports/shadow")
RULES=("cash","evening","frozen","own","all","interactions","cross_frozen","cross_own")
HALF_LIFE=180
PENALTY=.1
STAKE=125.


class Online:
    """Sufficient statistics for ridge regression with an unpenalized intercept."""
    def __init__(self,width):
        self.gram=np.zeros((width+1,width+1))
        self.rhs=np.zeros(width+1)
        self.latest=None
        self.n=0

    def close(self,day,x,y):
        if self.latest is not None and day<=self.latest:
            raise ValueError("Non-increasing close")
        if (x.shape!=(len(y),len(self.rhs)-1) or not np.isfinite(x).all()
                or not np.isfinite(y).all() or day%DAY):
            raise ValueError("Invalid daily feedback")
        factor=1. if self.latest is None else .5**((day-self.latest)/DAY/HALF_LIFE)
        z=np.column_stack([np.ones(len(y)),x])
        self.gram=self.gram*factor+z.T@z
        self.rhs=self.rhs*factor+z.T@y
        self.n+=len(y)
        self.latest=day

    def weights(self,day):
        if self.latest is None or day<=self.latest or self.n==0:
            raise ValueError("Feedback must be settled before prediction")
        reg=np.eye(len(self.rhs))*(self.gram[0,0]*PENALTY)
        reg[0,0]=0
        return np.linalg.solve(self.gram+reg,self.rhs)


def expand(features,assets,center,scale,interactions):
    z=np.clip((features-center)/scale,-4.,4.)
    if interactions:
        i,j=np.triu_indices(len(INPUTS))
        z=np.column_stack([z,z[:,i]*z[:,j]])
    identifiers=np.array([[a==s+"USDT" for s in SYMBOLS] for a in assets],dtype=float)
    return np.column_stack([z,identifiers,np.eye(6)])


def pick(predictions):
    """Accept the first positive estimate, without ranking later observations."""
    return next((i for i,score in enumerate(predictions) if score>0),None)


def walk(observations,lookup):
    if any(b[0]<=a[0] for a,b in zip(observations,observations[1:])):
        raise ValueError("Invalid timing")
    prior=np.array([v for d,row in observations if d<START for _,v in row])
    if len(prior)<1000 or not np.isfinite(prior).all():
        raise ValueError("Insufficient warm-up")
    center,scale=prior.mean(0),prior.std(0).clip(1e-8)
    models={}
    for day,items in observations:
        assets=[a for a,_ in items]
        x=np.array([v for _,v in items])
        features={k:expand(x,assets,center,scale,k) for k in (False,True)}
        choices={"cash":None,"evening":5}
        scores={}
        histories={}
        for rule in RULES[2:]:
            design=features[rule=="interactions" or rule.startswith("cross_")]
            if rule not in models:
                models[rule]=Online(design.shape[1])
            model=models[rule]
            if day>=START:
                w=model.weights(day)
                scores[rule]=w[0]+design@w[1:]
                choices[rule]=pick(scores[rule])
                histories[rule]=(model.latest,model.n)
        # Only here, after all six predictions and the single choice have been fixed,
        # reveal the completed outcomes. No-fill slots do not become training labels.
        realized={}
        for mode in ("normal","thin"):
            batch=[]
            for i,asset in enumerate(assets):
                symbol,paid,net=lookup.get((mode,day,i),(asset,0.,0.))
                if symbol!=asset or not 0<=paid<=STAKE+1e-7 or (not paid and net!=0):
                    raise ValueError("Mismatched opportunity")
                batch.append((paid,net))
            realized[mode]=batch
        if day>=START:
            yield day,assets,choices,scores,histories,realized
        valid=[j for j,(paid,_) in enumerate(realized["normal"]) if paid>0]
        for rule,model in models.items():
            idx=valid
            if day>=START:
                if rule in ("frozen","cross_frozen"):
                    continue
                if rule in ("own","cross_own"):
                    idx=[i for i in valid if i==choices[rule]]
            if idx:
                model.close(day,features[rule=="interactions" or rule.startswith("cross_")][idx],
                            np.array([realized["normal"][j][1]/STAKE for j in idx]))


def summary(daily):
    out=[]
    for market in ("normal","thin"):
        for rule in RULES:
            for label,start,end in (("full",START,LAST),("early",START,SPLIT),("recent",SPLIT,LAST)):
                rows=[r for r in daily if r[0]==market and r[1]==rule and start<=r[2]<end]
                net=[r[-1] for r in rows]
                curve=10000+np.cumsum([0.,*net])
                calendar={r[2]:r for r in rows}
                weeks=[]
                for d in calendar:
                    if (d//DAY+3)%7==0 and all(d+i*DAY in calendar for i in range(7)):
                        week=[calendar[d+i*DAY] for i in range(7)]
                        weeks.append((sum(r[-2]>0 for r in week),math.fsum(r[-1] for r in week)))
                out.append([market,rule,label,len(rows),sum(r[3] is not None for r in rows),
                            sum(r[-2]>0 for r in rows),sum(x>0 for x in net),len(weeks),
                            sum(n>0 for n,_ in weeks),sum(x>0 for _,x in weeks),
                            math.fsum(net),math.fsum(sorted([*net,0.,0.,0.])[:-3]),
                            max(1-curve/np.maximum.accumulate(curve))])
    return out


def run():
    daily,diagnostics=[],[]
    for day,assets,choices,scores,histories,realized in walk(list(inputs()),results()):
        for rule,j in choices.items():
            for mode,batch in realized.items():
                paid,pnl=(0.,0.) if j is None else batch[j]
                daily.append([mode,rule,day,j,assets[j] if j is not None else "",paid,pnl])
            if rule in scores:
                cutoff,n=histories[rule]
                for i,score in enumerate(scores[rule]):
                    diagnostics.append([utc(day)[:10],rule,utc(cutoff)[:10],n,TIMES[i],assets[i],
                                        score*STAKE,int(i==j),*realized["normal"][i]])
    totals=summary(daily)
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"summary.csv","market rule period days attempts trades wins weeks active positive "
             "net_usdt excluding_best_three closed_drawdown",totals)
    save_csv(OUT/"daily.csv","market rule day planned_utc asset paid net_usdt",
             ([mode,rule,utc(day)[:10],TIMES[j] if j is not None else "",*rest]
              for mode,rule,day,j,*rest in daily))
    save_csv(OUT/"forecasts.csv","day rule trained_through observations planned_utc asset expected_usdt "
             "chosen paid simulated_net_usdt",diagnostics)
    for r in totals:
        if r[0]=="normal" and r[2]=="full":
            print(r)


if __name__=="__main__":
    run()
