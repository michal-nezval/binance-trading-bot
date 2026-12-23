"""Pokus 140, data do 30. 11. 2026 stejnými pravidly jako vývoj (burzy109.metrics, burzy109.uses) a opravené poplatky sítí. Žádné výnosy."""
import sys,json,time,re; sys.path[:0]=["/tmp/claude-0/s/039803612003/scratchpad/lab/m140","/home/user/binance-trading-bot"]
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
import burzy109 as b, lab95 as l, requests
H=Path(__file__).parent; END=datetime(2026,12,1,tzinfo=timezone.utc); b.LAST=END; day=lambda t:f"{datetime.fromtimestamp(int(t),timezone.utc):%Y-%m-%d}"
lab=l.Lab("full"); w=lab.p.index>="2020-06-01"; coins=[c for j,c in enumerate(lab.p.names) if lab.ok[100][w][:,j].any()]; coins=sorted(set(coins)|{b.OTHER[c] for c in coins if c in b.OTHER}); print("mincí",len(coins),flush=True)
def save(n,f):
    p=H/(n+".json")
    if not p.exists(): p.write_text(json.dumps(f()))
    return json.loads(p.read_text())
src=Path(b.__file__).read_text(); assert src.count('end_time="2024-12-31"')==1; ns={}; exec(compile(src.split('def metrics')[1].join(["def metrics",""]).split("# Protokol se stejnou")[0].replace('end_time="2024-12-31"','end_time="2026-11-30"'),"m","exec"),vars(b)|{},ns); metrics=ns["metrics"]
cm=save("zasoba",lambda:metrics(coins,["CapMrktEstUSD","AdrActCnt"]))
import signal140 as g
def more():
    out={}
    for r in b.pages("https://community-api.coinmetrics.io/v4/timeseries/asset-metrics",assets=",".join(g.MORE.values()),metrics="AdrActCnt",frequency="1d",start_time="2020-06-01",end_time="2026-11-30",page_size=10000):
        if r.get("AdrActCnt") is not None: out.setdefault(r["asset"],{})[r["time"][:10]]=float(r["AdrActCnt"])
    return out
save("navic",more)
L=json.loads((b.OUT/"poplatky.json").read_text()); ch={}
for c in L["chains"]:
    if c.get("tokenSymbol") and (c.get("tvl") or 0)>0: ch.setdefault(c["tokenSymbol"].upper(),[]).append((c["tvl"],c["name"]))
ch={k:max(v)[1] for k,v in ch.items()}|{"MATIC":"Polygon","FTM":"Fantom","LUNC":"Terra Classic"}; [ch.pop(k,None) for k in("LUNA","DYDX","RUNE")]
slugs={p["slug"] for p in L["fees"]}
def series(u):
    return {day(t):float(v) for t,v in (b.ask(u,excludeTotalDataChartBreakdown="true") or {}).get("totalDataChart") or [] if v is not None and int(t)<END.timestamp()}
def app(c):
    urls=[f"https://api.llama.fi/overview/fees/"+requests.utils.quote(ch[c])] if c in ch and ch[c] in L["fees-chains"] else [f"https://api.llama.fi/summary/fees/{p['slug']}" for p in L["protocols"] if (p.get("symbol") or "").upper()==c and p["slug"] in slugs and c not in b.WRONG and (c,p["slug"]) not in b.WRONG_ONE]
    t={}
    for u in urls[:8]:
        for d,v in series(u).items(): t[d]=t.get(d,0)+v
    return c,t
def run(f,items):
    with ThreadPoolExecutor(3) as ex: return {c:t for c,t in ex.map(f,items) if t}
save("aplikace",lambda:run(app,coins))
S=re.search(r"SLUG=dict\((.*)\)",(H.parent/"oponent/oprava_poplatku.py").read_text())[1]; SLUG=eval("dict("+S+")")
def net(c):
    s=SLUG[c] if c in SLUG else re.sub(r"[^a-z0-9]+","-",ch[c].lower()).strip("-")
    if not s: return c,{}
    j=b.ask(f"https://api.llama.fi/summary/fees/{s}",excludeTotalDataChartBreakdown="true",dataType="dailyFees")
    if not j or j.get("protocolType")!="chain" and j.get("category")!="Chain": return c,{}
    return c,{day(t):float(v) for t,v in j.get("totalDataChart") or [] if v is not None and int(t)<END.timestamp()}
x=save("site",lambda:run(net,[c for c in coins if c in SLUG or c in ch])); print({k:len(json.loads((H/(k+".json")).read_text())) for k in("aplikace","site")},"nové sítě",sorted(set(x)-set(SLUG)))
