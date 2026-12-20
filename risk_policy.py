"""Size new entries from completed UTC sessions only."""
from dataclasses import dataclass,field

DAY=86400000
RULES=("unchanged","losses","stopped","brake","boost","adaptive","larger")


def after_stop(day,stop_day):
    """Reduce for the seven UTC days following a stop on this pair."""
    return stop_day is not None and 1<=day-stop_day<=7


def record_stop(stops,carry,key,day):
    """Renew tomorrow's cooldown without cancelling an existing reduction today."""
    if after_stop(day,stops.get(key)):
        carry[key]=day
    stops[key]=day


def reduced_today(stops,carry,key,day):
    return after_stop(day,stops.get(key)) or carry.get(key)==day


@dataclass
class History:
    last:int|None=None
    losses:list=field(default_factory=list)
    stopped:dict=field(default_factory=dict)
    won:bool=False

    def close(self,t,net,stops):
        day=t//DAY
        if self.last is not None and day<=self.last:
            raise ValueError("Sessions out of order")
        self.last=day
        self.won=net>0
        self.losses=(self.losses+[day])[-2:] if net<0 else []
        for pair in stops:
            self.stopped[pair]=day

    def size(self,rule,t,pair,weight,count,trend):
        day=t//DAY
        if self.last is not None and day<=self.last:
            raise ValueError("Require completed prior sessions")
        if rule not in RULES or count<1 or not 0<weight<=.35 or weight*count>.60000001:
            raise ValueError("Invalid sizing parameters")
        losses=len(self.losses)==2 and self.losses[0]>=day-7
        stopped=after_stop(day,self.stopped.get(pair))
        if ((losses and rule in ("losses","brake","adaptive")) or
                (stopped and rule in ("stopped","brake","adaptive"))):
            return weight*.5
        boost=self.last==day-1 and self.won
        if trend and (rule=="larger" or (rule in ("boost","adaptive") and boost)):
            return min(weight*1.5,.60/count,.35)
        return weight
