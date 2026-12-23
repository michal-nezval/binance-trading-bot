"""Pokus 148: hodinové svíčky spotu 2017-08 až 2020-12 (páry BTC a USDT), Coin Metrics a poplatky sítí. Žádné výnosy signálů."""
import sys,io,re,json,time,zipfile,threading,urllib.parse; sys.path[:0]=["/tmp/claude-0/s/039803612003/scratchpad/lab/m140","/home/user/binance-trading-bot"]
import numpy as np,pandas as pd,requests
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
H=Path(__file__).parent; T=threading.local(); B="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"; START=pd.Timestamp("2017-08-01"); MONTHS=[f"{m:%Y-%m}" for m in pd.date_range("2017-08-01","2020-12-01",freq="MS")]; HOURS=int((pd.Timestamp("2021-01-01")-START)/pd.Timedelta(hours=1))
def ses():
    if not hasattr(T,"s"): T.s=requests.Session()
    return T.s
def symbols():
    out,marker=[],""
    while True:
        x=ses().get(B,params=dict(prefix="data/spot/monthly/klines/",delimiter="/",marker=marker),timeout=60).text; k=re.findall(r"<Prefix>data/spot/monthly/klines/([^/<]+)/</Prefix>",x); out+=k
        if "<IsTruncated>true" not in x: return sorted(set(out))
        marker=re.search(r"<NextMarker>(.*?)</NextMarker>",x)[1]
def month(job):
    s,m=job
    for k in range(5):
        try:
            r=ses().get(f"https://data.binance.vision/data/spot/monthly/klines/{s}/1h/{s}-1h-{m}.zip",timeout=60)
            if r.status_code==404: return s,None
            r.raise_for_status(); z=zipfile.ZipFile(io.BytesIO(r.content)); d=pd.read_csv(z.open(z.namelist()[0]),header=None,usecols=[0,4,7]); d=d[pd.to_numeric(d[0],errors="coerce").notna()].astype(float); at=((d[0].to_numpy()/1000-START.timestamp())//3600).astype(int); return s,(at,d[4].to_numpy(),d[7].to_numpy())
        except requests.RequestException: time.sleep(2*(k+1))
    raise OSError(s+m)
if __name__=="__main__":
    a=symbols(); first={m for m in MONTHS}; use=[s for s in a if s.endswith("BTC") or s.endswith("USDT") and not re.search(r"(UP|DOWN|BULL|BEAR)USDT$",s)]; print("symbolů",len(a),"kandidátů",len(use),flush=True)
    # měsíce, které pár má, zjistí výpis složky
    def have(s):
        x=ses().get(B,params=dict(prefix=f"data/spot/monthly/klines/{s}/1h/"),timeout=60).text; return [(s,m) for m in re.findall(r"-1h-(\d{4}-\d\d)\.zip</Key>",x) if m in first]
    with ThreadPoolExecutor(24) as ex: jobs=[j for q in ex.map(have,use) for j in q]
    print("souborů",len(jobs),"párů",len({j[0] for j in jobs}),flush=True); names=sorted({j[0] for j in jobs}); pos={s:i for i,s in enumerate(names)}; C,Q=(np.full((HOURS,len(names)),np.nan,np.float64) for _ in range(2)); t0=time.time()
    with ThreadPoolExecutor(24) as ex:
        for n,(s,x) in enumerate(ex.map(month,jobs)):
            if x: k=(x[0]>=0)&(x[0]<HOURS); C[x[0][k],pos[s]]=x[1][k]; Q[x[0][k],pos[s]]=x[2][k]
            if n%2000==0: print(n,round(time.time()-t0),flush=True)
    np.savez_compressed(H/"spot.npz",C=C,Q=Q,names=np.array(names)); print("KONEC svíčky",C.shape,round(time.time()-t0))
