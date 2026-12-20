"""Self-contained Czech exploration of daily learning on historical trade opportunities."""
import json
from pathlib import Path

from report import atomic
from shadow_audit import load
from shadow_learning import OUT


def build():
    summaries=load("summary.csv")
    series={}
    for r in load("daily.csv"):
        if float(r["paid"])>0:
            series.setdefault(r["market"]+"_"+r["rule"],[]).append([r["day"],float(r["net_usdt"])])
    data=json.dumps([summaries,series],allow_nan=False).replace("<",r"\u003c")
    template=Path(__file__).with_name("shadow_view.html").read_text(encoding="utf-8")
    atomic(OUT/"index.html",template.replace("__DATA__",data))


if __name__=="__main__":
    build()
