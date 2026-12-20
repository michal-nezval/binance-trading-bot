"""Reproducible, pickle-free cache of verified historical trades used by 71/72."""
from pathlib import Path
import json
import shutil
import numpy as np
from confirm72 import (original,prepare,digest,atomic,read,check,lower_priority,ASSETS,
                       stamp,CONTROL,OUT as UP)
from history24_source import FLOOR
from tape71 import inventory

SPEC = json.loads(Path("plan74.json").read_text())
ROOT = Path("data/cache74")
INDEX = ROOT/"manifest.json"
OUT = Path("reports/branches74")


def provenance():
    for folder in (UP,CONTROL):
        file = folder/"result.json"
        check(digest(file)==SPEC["parents"][folder.name],"Changed parent")
        record = json.loads(file.read_text())
        for name,value in record["files"].items():
            check(digest(folder/name)==value,"Changed evidence")
        for name,value in record.get("sources",{}).items():
            check(digest(Path(name))==value,"Changed execution")
        if folder==UP:
            check(digest(Path("confirm72.py"))==record["code"],"Changed model 72")
    return {f:digest(Path(f)) for f in ("tape71.py","source71.py","cache74.py","plan74.json")}


def build():
    lower_priority()
    ROOT.mkdir(exist_ok=True,parents=True)
    sources = provenance()
    check(shutil.disk_usage(ROOT).free>FLOOR+200_000_000,"Not enough disk space")
    p = original()
    cache,facts = prepare(p)
    expected = read("coverage.csv",CONTROL)
    hashes = {}
    for row,ref in zip(facts,expected,strict=True):
        check(list(map(str,row))==list(ref.values()),"Different tape coverage")
        day,asset = row[:2]
        prior,raw,(buys,sells) = cache[stamp(day),ASSETS.index(asset)]
        file = ROOT/(day+"-"+asset+".npz")
        with file.with_suffix(".tmp").open("wb") as stream:
            np.savez(stream,prior=prior,raw=raw,buy=np.stack(buys),sell=np.stack(sells))
        file.with_suffix(".tmp").replace(file)
        hashes[file.name] = digest(file)
    check(sources==provenance(),"Changed during build")
    atomic(INDEX,json.dumps(dict(files=hashes,code=sources),indent=2))
    print("Paired days",len(hashes),"bytes",sum((ROOT/n).stat().st_size for n in hashes))


def load():
    meta = json.loads(INDEX.read_text())
    check(meta["code"]==provenance(),"Cache outdated")
    p = original()
    cache = {}
    for r in inventory(p):
        date,a = r["day"],r["asset"]
        path = ROOT/(date+"-"+a+".npz")
        check(digest(path)==meta["files"][path.name],"Bad cached tape")
        with np.load(path,allow_pickle=False) as f:
            cache[stamp(date),ASSETS.index(a)] = (f["prior"].item(),f["raw"],(tuple(f["buy"]),tuple(f["sell"])))
    check(len(cache)==len(meta["files"]),"Wrong cached pairs")
    return p,cache


if __name__=="__main__":
    build()
