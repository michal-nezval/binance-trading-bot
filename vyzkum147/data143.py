"""Pokus 143: CapMVRVCur z Coin Metrics community, denně, 2020-06-01 až 2024-12-31. Žádné pozdější dny."""
import sys,json,time,requests; sys.path.insert(0,"/home/user/binance-trading-bot")
from pathlib import Path
import lab95 as l
from burzy109 import OTHER
H=Path(__file__).parent; S=requests.Session(); S.headers["User-Agent"]="research"; B="https://community-api.coinmetrics.io/v4"
def pages(u,**q):
    out=[]
    while u:
        for w in(2,5,10,20,40,0):
            r=S.get(u,params=q,timeout=60)
            if r.status_code==200: break
            print(r.status_code,r.text[:300]); time.sleep(w)
        r.raise_for_status(); x=r.json(); out+=x["data"]; u,q=x.get("next_page_url"),{}; time.sleep(1)
    return out
names=l.Lab("dev").p.names; want=set(names)|{OTHER[c] for c in names if c in OTHER}
cat={m:{a["asset"] for a in pages(B+"/catalog-v2/asset-metrics",metrics=m,page_size=10000) if any(f["frequency"]=="1d" and f.get("community",True) for k in a["metrics"] for f in k["frequencies"])} for m in("CapMVRVCur","CapMrktCurUSD","PriceUSD")}
have=cat["CapMVRVCur"]; print({m:len(v) for m,v in cat.items()}); print("MVRV celý seznam",sorted(have))
ids=sorted({c.lower() for c in want if c.lower() in have}|{a for a in have if "_" in a and a.split("_")[0].upper() in want}|({"avaxc","shib_eth","lrc_eth","flow_native"}&have)); print("naše",len(ids),ids)
out={}
for m,g in(("CapMVRVCur",ids),("CapMrktCurUSD",[a for a in ids if a in cat["CapMrktCurUSD"]]),("PriceUSD",[a for a in ids if a in cat["PriceUSD"]])):
    out[m]={}
    for i in range(0,len(g),30):
        for d in pages(B+"/timeseries/asset-metrics",assets=",".join(g[i:i+30]),metrics=m,frequency="1d",start_time="2020-06-01",end_time="2024-12-31",page_size=10000):
            if d.get(m) is not None: assert d["time"]<"2025"; out[m].setdefault(d["asset"],{})[d["time"][:10]]=float(d[m])
    print(m,"mincí",len(out[m]),"řádků",sum(map(len,out[m].values())),flush=True)
(H/"data/mvrv.json").write_text(json.dumps(out))
