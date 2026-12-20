"""Re-fit the contrast model without selecting episode starts."""
from pathlib import Path
import json
from contrast52 import BASE,ATR,digest,sources as control_sources,train
from bias52 import ungrouped,main as compare
from replay40 import replay
from verify40 import read,main as audit
from attribution44 import evaluate

OUT = Path("reports/ungroup53")
RULES = json.loads(Path("plan53.json").read_text())


def sources():
    return {**control_sources(),**{f:digest(Path(f)) for f in ("plan53.json","ungroup53.py","bias52.py")}}


def pairs(c,x,t):
    return list(ungrouped(c,x[...,ATR],t))


if __name__=="__main__":
    train(OUT,sources,RULES,pairs)
    benchmark, = [r for r in read("simulation.csv",BASE) if r["quote"]=="USDC" and r["scenario"]=="normal"]
    replay(OUT,sources(),benchmark=benchmark)
    audit(OUT)
    compare(OUT,"53")
    evaluate((("53",OUT),),OUT/"attribution")
