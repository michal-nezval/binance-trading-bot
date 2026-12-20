"""One 95-second public feed check. Does not open trading ledgers or place any orders."""
import json
import subprocess
from collections import Counter,deque
from report import save_csv
from support25 import History,FIELDS
from support25_replay import DEST
from ws_paper import ASSETS,BASE


def observe(lines):
    histories={a:History() for a in ASSETS}
    records=[]
    summary=None
    for line in lines:
        r=json.loads(line)
        if "counts" in r:
            summary=r
            continue
        if r["type"]=="gap":
            for asset in ([r["asset"]] if r.get("asset") else ASSETS):
                histories[asset]=History()
            continue
        a,t=r["asset"],r["t"]
        h=histories[a]
        h.book(t,r["bids"])
        flow=r["flow"]
        if not flow["ready"] or flow["last"]<t-3000 or not -1000<=r["received"]-t<=3000:
            continue
        h.sales=deque(r["sales"])
        stats,levels=h.inspect(t)
        if levels:
            records.append([a,t,r["received"],flow["last"],*(stats[k] for k in FIELDS)])
    if not summary or not records:
        raise ValueError("No complete live measurements")
    return records,summary


def run():
    with subprocess.Popen(["node",str(BASE/"ws_feed.cjs"),"--support-probe"],cwd=BASE,
                          stdout=subprocess.PIPE,text=True,encoding="utf-8") as p:
        try:
            records,summary=observe(p.stdout)
            if p.wait(timeout=10):
                raise ValueError("Feed probe failed")
        finally:
            if p.poll() is None:
                p.terminate()
    DEST.mkdir(exist_ok=True,parents=True)
    save_csv(DEST/"probe.csv","asset signal received last_trade "+" ".join(FIELDS),records)
    print(summary)
    print(Counter(r[0] for r in records),Counter(r[-1] for r in records))


if __name__=="__main__":
    run()
