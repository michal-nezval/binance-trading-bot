"""Identify residual inventory effects and isolate actual account re-entry changes."""
from pathlib import Path
import json
import numpy as np
from exit57 import OUT,CACHE,SPEC,digest,check,save_csv,DAY
from wait58 import OUT as GATE
from verify40 import read,compare
from attribution44 import intervals
from winners51 import LEFT,RIGHT


def inventory():
    path = CACHE/"test.npz"
    check(digest(path)==json.loads((OUT/"training.json").read_text())["test"],"Changed predictions")
    with np.load(path,allow_pickle=False) as data:
        e,p = data["events"],data["score"]
    dates = ((e[:,0]-LEFT)//DAY).astype(int)
    n = (RIGHT-LEFT)//DAY
    clean = (e[:,6:]==0).all(1)
    delta = e[:,5]-e[:,4]
    rows = []
    for label,early in (("always",np.ones(len(p),bool)),("learned",p>0)):
        for sample,mask in (("all",np.ones(len(p),bool)),("settled",clean),("residual",~clean)):
            sell = mask&early
            gain = np.where(sell,delta,0.)
            daily = np.column_stack([np.bincount(dates,weights=v,minlength=n) for v in (mask,gain)])
            avg,bounds,_ = intervals(daily)
            rows.append([label,sample,int(mask.sum()),int(sell.sum()),int((sell&(delta>0)).sum()),
                         int((sell&(e[:,4]>0)&(e[:,5]<=0)).sum()),int((sell&(e[:,4]<=0)&(e[:,5]>0)).sum()),
                         float(gain.sum()/len(e)),avg[0],*bounds[:,0]])
    save_csv(OUT/"residual.csv","method sample events sales improved lost_wins saved contribution_bp mean_bp lo hi",rows)


def decisions():
    def ledger(folder,model,method):
        return {(r["decision"],r["asset"]):float(r["net"]) for r in read("trades.csv",folder)
                if r["quote"]=="USDC" and r["scenario"]=="normal" and r.get("model",model)==model
                and r.get("variant",method)==method}
    rows,summary = [],[]
    for m in SPEC["models"]:
        old = ledger(Path("reports")/m,m,"original")
        for folder,v in ((OUT,"always"),(OUT,"learned"),(GATE,"guarded")):
            new = ledger(folder,m,v)
            total = 0.
            for label,keys in (("shared",old.keys()&new.keys()),("removed",old.keys()-new.keys()),
                               ("added",new.keys()-old.keys())):
                delta = sum(new.get(k,0.)-old.get(k,0.) for k in keys)
                summary.append([m,v,label,len(keys),delta])
                total += delta
                for k in sorted(keys):
                    rows.append([m,v,label,*k,old.get(k),new.get(k),new.get(k,0.)-old.get(k,0.)])
            compare(total,sum(new.values())-sum(old.values()))
    save_csv(OUT/"entry_changes.csv","model variant entry_group decision asset original new delta",rows)
    save_csv(OUT/"entry_totals.csv","model variant entry_group entries delta",summary)


if __name__=="__main__":
    inventory()
    decisions()
