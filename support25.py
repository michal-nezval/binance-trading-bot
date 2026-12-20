"""Bound price-level depth loss unexplained by aggressive sales. No order identities."""
from collections import defaultdict,deque
from math import fsum,isfinite

SPAN=30000
END_LAG=4000
PAD=1000
MAX_AGE=2000
ARMS=("base","protect","held")
FIELDS="start end last initial kept sold covered lost unseen state".split()


def classify(total,kept,sold,lost,unseen):
    if lost>=.5*total:
        return "faded"
    if kept>=.5*total and sold>=.05*total:
        return "held"
    if unseen>0:
        return "unknown"
    if sold<.05*total:
        return "untested"
    return "consumed"


def allowed(arm,state):
    if arm not in ARMS:
        raise ValueError(arm)
    return arm=="base" or (arm=="protect" and state!="faded") or (arm=="held" and state=="held")


def measure(first,last,sales,t):
    """Books in exchange ms. Sales in microseconds, in quote currency at their exact price."""
    start,old=first
    end,new=last
    if not (0<=t-END_LAG-end<=MAX_AGE and 0<=t-END_LAG-SPAN-start<=MAX_AGE):
        raise ValueError("Invalid snapshot window")
    for book in (old,new):
        if (len(book)!=20 or any(not (0<p<1e300 and 0<q<1e300 and isfinite(p*q)) for p,q in book)
                or any(a[0]<=b[0] for a,b in zip(book,book[1:]))):
            raise ValueError("Invalid bid levels")
    latest=dict(new)
    core,padded=defaultdict(float),defaultdict(float)
    timestamp=0
    for at,value,price in sales:
        if at>(t-3000)*1000:
            raise ValueError("Trade not yet visible")
        if (start-PAD)*1000<=at<=(end+PAD)*1000:
            padded[price]+=value
            if (start+1)*1000<=at<(end+1)*1000:
                core[price]+=value
            timestamp=max(timestamp,at)
    levels=[]
    for p,q in old[:5]:
        initial=p*q
        unknown=p<new[-1][0]
        final=None if unknown else p*latest.get(p,0.)
        remaining=0. if unknown else min(initial,final)
        drop=0. if unknown else initial-remaining
        explained=min(drop,padded[p])
        levels.append((p,initial,final,remaining,core[p],padded[p],explained,drop-explained,
                       initial if unknown else 0.))
    initial,kept,sold,covered,lost,unseen=[fsum(r[i] for r in levels) for i in (1,3,4,6,7,8)]
    state=classify(initial,kept,sold,lost,unseen)
    return dict(zip(FIELDS,(start,end,timestamp,initial,kept,sold,covered,lost,unseen,state))),levels


class History:
    def __init__(self):
        self.books=deque()
        self.sales=deque()

    def book(self,t,levels):
        if self.books and t<=self.books[-1][0]:
            raise ValueError("Reversed quotes")
        if self.books and t-self.books[-1][0]>3000:
            self.books.clear()
        self.books.append((t,levels))
        while self.books[0][0]<t-END_LAG-SPAN-MAX_AGE:
            self.books.popleft()
        while self.sales and self.sales[0][0]<(t-40000)*1000:
            self.sales.popleft()

    def inspect(self,t):
        if not self.books or self.books[-1][0]!=t:
            raise ValueError("Missing signal quote")
        pair=[]
        for boundary in (t-END_LAG-SPAN,t-END_LAG):
            snap=next((x for x in reversed(self.books) if x[0]<=boundary),None)
            if not snap or boundary-snap[0]>MAX_AGE:
                return dict.fromkeys(FIELDS[:-1],None)|{"state":"missing"},[]
            pair.append(snap)
        return measure(*pair,self.sales,t)
