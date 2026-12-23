"""Pokus 137, krok 0: kalendář jednorázových uvolnění z DefiLlama. Žádné ceny ani výnosy. Kontrakty Binance podle místního panelu."""
import json, sys, time, collections, statistics, concurrent.futures as cf, requests, hashlib
from pathlib import Path
R=Path(__file__).parent/"data"; (R/"e").mkdir(exist_ok=True); B="https://defillama-datasets.llama.fi/"
sys.path.insert(0,"/home/user/binance-trading-bot")
import pandas as pd
import lab95 as l
names=set(l.Lab("full").p.names)
idx=json.load(open(R/"emissionsIndex.json"))["data"]
ALIAS={"MATIC":["MATIC","POL"],"POL":["MATIC","POL"],"RENDER":["RNDR","RENDER"],"S":["FTM","S"],"SKY":["SKY"],"GRAM":["TON","GRAM"],"A":["EOS","A"]}
jobs=[]
for x in idx:
    p=x.get("tokenPrice") or []; slug=x.get("protocolSlug")
    s=((p[0].get("symbol") if p else "") or "").upper()
    for a in ALIAS.get(s,[s]):
        c=next((k for k in(a,"1000"+a,"1000000"+a) if k in names),None)
        if c and slug: jobs.append((c,slug,x["name"],x.get("gecko_id")))
nosym=[(x.get("protocolSlug") or x.get("name"),) for x in idx if not (x.get("tokenPrice") or [])]
print("v rejstříku",len(idx),"bez ceny/symbolu",len(nosym),"spárováno",len(jobs),"mincí",len({j[0] for j in jobs}))
def get(j):
    f=R/"e"/(j[1].replace("/","_")+".json")
    if not f.exists():
        for k in range(4):
            r=requests.get(B+"emissions/"+j[1],timeout=60)
            if r.ok: f.write_bytes(r.content); break
            if r.status_code in(403,404): break
            time.sleep(2*(k+1))
    return j if f.exists() else None
with cf.ThreadPoolExecutor(6) as ex: got=[g for g in ex.map(get,jobs) if g]
print("staženo",len(got),"chybí",[j[1] for j in jobs if j not in got][:30]); json.dump(got,open(R/"mapa.json","w"))
print("bez symbolu:",[n[0] for n in nosym][:80])
