"""Simulate simultaneous drawdowns in four minute-level markets."""
from dataclasses import replace
import numpy as np
from micro import Case, DEV, CHECK, START, SPLIT, END, eligible_minutes, first, load, publish, simulate, stamp


def market_events(raw,case,minimum):
    qualified = np.sum([row[0] for row in raw.values()],axis=0)>=minimum
    duration = 121+case.delay
    qualified &= np.arange(len(qualified))%1440+duration<=1425
    times = first(np.flatnonzero(qualified),duration)
    return {symbol:(times,change,ratio) for symbol,(_,change,ratio) in raw.items()}


def experiments(series,origin):
    for trigger,rule in (("fast",Case(drop=.03)),("deep",Case(drop=.05)),("hour",Case(rolling=True))):
        raw={a:eligible_minutes(rows,rule) for a,rows in series.items()}
        for delay in (1,15):
            for minimum in (1,2):
                case = replace(rule,delay=delay,fraction=.20)
                preset = market_events(raw,case,minimum)
                for stress in (False,True):
                    plan = replace(case,share=.005,slip=.002) if stress else case
                    name=f"{trigger}_{delay}m_{minimum}"+("_thin" if stress else "")
                    yield name,simulate(series,plan,origin,preset=preset)


def run(label,start,end):
    origin=stamp(start+"-01")
    series={a:load(a,start,end) for a in DEV+CHECK}
    publish(label,origin,experiments(series,origin))


if __name__=="__main__":
    run("market",START,SPLIT)
    run("market_recent",SPLIT,END)
