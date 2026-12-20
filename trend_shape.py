"""Rank positive weekly returns using only daily closes through yesterday."""
import math
from statistics import median

RULES=("weekly","ex_jump","straight","median","surge","recent")


def scores(closes):
    if len(closes)!=8 or not all(0<x<math.inf for x in closes):
        raise ValueError("Require eight valid closes")
    moves=[math.log(b/a) for a,b in zip(closes,closes[1:])]
    weekly=closes[-1]/closes[0]-1
    travel=math.fsum(abs(m) for m in moves)
    return dict(weekly=weekly,ex_jump=math.fsum(moves)-max(moves),
                straight=math.fsum(moves)/travel if travel else 0.,
                median=median(moves),surge=max(moves),recent=math.fsum(moves[-2:]))


def select(values,rule):
    if rule not in RULES:
        raise ValueError("Unknown ranking")
    eligible=[a for a,s in values.items() if s["weekly"]>0]
    return tuple(sorted(eligible,key=lambda a:(-values[a][rule],-values[a]["weekly"],a))[:2])


def favor_weights(weights,recent):
    """Rebalance two weekly leaders only if exactly one also leads over two days."""
    shared=weights.keys() & set(recent)
    if len(weights)!=2 or len(shared)!=1:
        return dict(weights)
    amount=.5*min(weights.values())
    return {a:w+(amount if a in shared else -amount) for a,w in weights.items()}
