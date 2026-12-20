"""Deterministic competitors for account 24. Fit only on observations closed before UTC midnight."""
import math
import numpy as np

from learner24 import DAY,FEATURES,fit,predict

METHODS=("ridge","neighbors","trees")
VERSION="v1"


def branch(x,y,w,rng,depth):
    """Choose one of five random splits by reduction in weighted squared error."""
    mean=float(w@y/w.sum())
    if not depth or len(y)<32:
        return mean
    best=None
    gain=0.
    for j in rng.choice(x.shape[1],5,replace=False):
        cut=x[rng.integers(len(y)),j]
        left=x[:,j]<=cut
        if min(left.sum(),len(y)-left.sum())<16:
            continue
        wl,wr=w[left].sum(),w[~left].sum()
        delta=float(w[left]@y[left]/wl-w[~left]@y[~left]/wr)
        value=wl*wr*delta**2
        if value>gain:
            gain=value
            best=j,cut,left
    if best is None:
        return mean
    j,cut,left=best
    return (j,cut,branch(x[left],y[left],w[left],rng,depth-1),
            branch(x[~left],y[~left],w[~left],rng,depth-1))


def leaf(node,x):
    while isinstance(node,tuple):
        j,cut,left,right=node
        node=left if x[j]<=cut else right
    return node


class Contest:
    def __init__(self,examples,day,*,days=90,half_life=30):
        self.ridge=fit(examples,day,days=days,half_life=half_life)
        if self.ridge is None:
            raise ValueError("Insufficient training examples")
        self.day=day
        self.n=len(examples)
        times,x,y=zip(*examples)
        self.x,self.y=np.array(x),np.array(y)
        self.w=.5**((day-np.array(times))/DAY/half_life)
        self.w/=self.w.sum()
        self.mean=float(self.w@self.y)
        self.scale=np.sqrt(self.w@((self.x-self.w@self.x)**2)+.1)
        rng=np.random.default_rng(2401)
        self.forest=[branch(self.x,self.y,self.w,rng,4) for _ in range(24)]

    def scores(self,features):
        x=np.asarray(features,dtype=float)
        if x.shape!=(len(FEATURES),) or not np.isfinite(x).all():
            raise ValueError("Invalid input vector")
        dist=(((self.x-x)/self.scale)**2).sum(axis=1)
        # Stable ties preserve the training ledger order.
        idx=np.argsort(dist,kind="stable")[:32]
        w=self.w[idx]
        near=float(w@self.y[idx]/w.sum())
        forest=math.fsum(leaf(tree,x) for tree in self.forest)/len(self.forest)
        return dict(ridge=predict(self.ridge,features),neighbors=near,trees=forest)
