"""Reproduce the recorded response signals from truncated prices using least squares."""
from collections import defaultdict
import math

import numpy as np

from btc_response import NAMES,OUT,WINDOW,days,detect
from minute_spot import MINUTE
from report import save_csv
from response_check import validate
from spot_archive import DAY


def check_one(history,signal):
    kind=signal["direction"]
    first=next((r for r in detect(history) if r[1]==kind),None)
    if first is None or first[0]+WINDOW!=history.shape[1] or NAMES[first[4][0]]!=signal["asset"]:
        raise ValueError("First eligible signal cannot be reproduced")
    # Work backwards from the last observable close, reserving the last return for prediction.
    sample=history[:,::-5,3][:,:290][:,::-1]
    returns=np.log(sample[:,1:]/sample[:,:-1])
    index=NAMES.index(signal["asset"])
    x=np.column_stack([np.ones(288),returns[0,:-1]])
    y=returns[index,:-1]
    coeff,residuals,rank,_=np.linalg.lstsq(x,y,rcond=None)
    if rank!=2:
        raise ValueError("Degenerate training sample")
    prediction=coeff[0]+coeff[1]*returns[0,-1]
    gap=prediction-returns[index,-1]
    sigma=math.sqrt(residuals[0]/286)
    expected=[coeff[1],prediction,gap,sigma,gap/sigma,np.corrcoef(x[:,1],y)[0,1]]
    for key,value in zip(("beta","prediction","gap","sigma","z","corr"),expected):
        if not math.isclose(value,float(signal[key]),rel_tol=1e-8,abs_tol=1e-11):
            raise ValueError("Cannot reproduce "+key)
    return [signal["decision_utc"],kind,signal["asset"],*expected]


def run():
    signals,_=validate()
    by_day=defaultdict(list)
    for r in signals:
        by_day[int(r["t"])//DAY*DAY].append(r)
    verified=[]
    for day,raw in days():
        for r in by_day[day]:
            d=(int(r["t"])-day)//MINUTE
            verified.append(check_one(raw[:,:WINDOW+d],r))
    if len(verified)!=len(signals):
        raise ValueError("Missing signal history")
    save_csv(OUT/"audit.csv","decision_utc direction asset beta prediction gap sigma z corr",verified)
    print("Verified",len(verified),"decisions using closed minutes only")


if __name__=="__main__":
    run()
