"""Use closed minutes only to confirm a turn after a five-minute selloff."""
import math

from daily_policy import EVENING

MINUTE=60000
CUTOFF=EVENING//MINUTE
RULES=("skip","direct","wait","green","buyers")


def decisions(btc,coin,start):
    """Keep the original asset fixed. Rows contain close, quote turnover and aggressive buys."""
    if not isinstance(start,int) or not 65<=start<=CUTOFF:
        raise ValueError("Invalid minute of selloff")
    stop=min(start+15,CUTOFF)
    if min(len(btc),len(coin))<stop:
        raise ValueError("Missing confirmation data")
    results={"direct":start}
    if stop==start+15:
        results["wait"]=stop
    for i in range(start,stop):
        green=buyers=True
        for rows in (btc,coin):
            previous=rows[i-1][0]
            close,quote,buy=rows[i]
            if not (0<previous<math.inf and 0<close<math.inf and 0<=buy<=quote<math.inf):
                raise ValueError("Invalid minute")
            green=green and close>previous and quote>0
            buyers=buyers and buy>.5*quote
        if green:
            results.setdefault("green",i+1)
            if buyers:
                results["buyers"]=i+1
                break
    return results
