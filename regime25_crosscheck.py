"""Rebuild hourly classifications from independently downloaded one-minute closes."""
from functools import lru_cache
import math

from archive25 import DATE,REGIME_CHECK
from market import STEP,stamp,utc
from minute_spot import read
from regime25 import day_states
from regime25_archive import lower_priority
from regime25_replay import KNOWN,DEST
from report import save_csv
from ws_paper import ASSETS


@lru_cache(maxsize=16)
def edges(month,asset):
    p=read(asset,month)[:,3]
    return list(p[-61::15]),list(p[14:1425:15])


def independent(day):
    start=stamp(day)
    closes={a:edges(utc(start-1)[:7],a)[0]+edges(day[:7],a)[1] for a in ASSETS}
    for i in range(96):
        diff={a:prices[i+4]/prices[i]-1 for a,prices in closes.items()}
        up=sum(v>0 for v in diff.values())
        down=sum(v<0 for v in diff.values())
        btc=diff['BTC']
        label='up' if btc>=.004-1e-12 and up>=6 else 'down' if btc<=-.004+1e-12 and down>=6 else 'side'
        yield start+i*STEP,btc,up,down,label


def compare(day):
    states=day_states(day)
    matched=0
    for t,btc,up,down,label in independent(day):
        s=states[t]
        if not math.isclose(s.btc,btc,abs_tol=1e-12) or (s.rising,s.falling,s.regime)!=(up,down,label):
            raise ValueError(f'Inconsistent regime {day} {t}')
        matched+=1
    if matched!=96:
        raise ValueError('Incomplete day')
    return [day,matched]


if __name__=='__main__':
    lower_priority()
    # The last monthly archive available locally is November 2026.
    rows=[compare(d) for d in sorted(KNOWN+REGIME_CHECK) if d!=DATE]
    DEST.mkdir(exist_ok=True,parents=True)
    save_csv(DEST/'minute-check.csv','day verified_quarters',rows)
    print('Minute-level matches',sum(x[1] for x in rows),'over',len(rows),'days')
