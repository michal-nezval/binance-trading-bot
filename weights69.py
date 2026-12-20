"""Rebalance extreme events only within training folds, preserving class mass."""
from pathlib import Path
import json
import numpy as np
from tails68 import OUT as CONTROL, SPEC, digest, check, sources as original, train_models
from review68 import review
from overlap68 import overlap

OUT = Path("reports/weights69")
RULES = json.loads(Path("plan69.json").read_text())


def sources():
    paths = (Path(__file__),Path("plan69.json"),CONTROL/"trades.csv",CONTROL/"scores.npz")
    return {**original(),**{str(f):digest(f) for f in paths}}


def weights(classes):
    if classes.ndim!=3 or not np.isin(classes,[0,1,2]).all():
        raise ValueError("Expected labels by day, time and symbol")
    w = np.ones(classes.shape)
    for label in (0,2):
        chosen = classes==label
        n = chosen.sum(axis=1,keepdims=True)
        if not n.any():
            raise ValueError("Missing tail")
        # A day with one extreme and one with twenty have equal total influence per asset.
        np.divide(chosen.sum()/np.count_nonzero(n),n,out=w,where=chosen)
        np.testing.assert_allclose(w[chosen].sum(),chosen.sum())
    return w


if __name__=="__main__":
    check(digest(CONTROL/"trades.csv")==RULES["control"],"Changed benchmark")
    train_models(OUT,sources,dict(base=SPEC,changes=RULES),weights)
    review(OUT,CONTROL,"68","69",sources)
    overlap(OUT)
