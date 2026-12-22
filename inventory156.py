"""Read the public spot listing, without credentials or exchange API access."""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from xml.etree import ElementTree as ET
import json
import source110 as s
from source110 import m
import spot_archive as spot

ROOT=m.BASE/"reports/early156"
CACHE=m.BASE/"data/early156"
LIMIT=8000000000
BASE="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"


def listing(symbol):
    prefix="data/spot/monthly/klines/"+symbol+"/1m/"
    xml=s.request(BASE+"?"+urlencode(dict(prefix=prefix,delimiter="/")),2000000)
    root=ET.fromstring(xml)
    m.check(root.findtext("{*}IsTruncated")=="false" and root.findtext("{*}Prefix")==prefix,"Incomplete index")
    keys={c.text for c in root.findall(".//{*}Key") if c.text.startswith(prefix)}
    stem=prefix+symbol+"-1m-"
    months=sorted(k[len(stem):-4] for k in keys if k.startswith(stem) and k.endswith(".zip")
                  and k+".CHECKSUM" in keys and k[len(stem):-4]<"2024-05")
    m.check(all(len(d)==7 for d in months) and months,"Missing months")
    return months


def run():
    ROOT.mkdir(exist_ok=True,parents=True)
    symbols=[asset+quote for quote in ("USDC","USDT") for asset in m.ASSETS]
    with ThreadPoolExecutor(4) as pool:
        result=dict(zip(symbols,pool.map(listing,symbols),strict=True))
    for k,v in result.items():
        print(k,len(v),v[0],v[-1])
    common={q:sorted(set.intersection(*(set(result[k+q]) for k in m.ASSETS))) for q in ("USDC","USDT")}
    print(common["USDC"],common["USDT"][0])
    m.atomic(ROOT/"months.json",json.dumps(dict(code=m.digest(m.BASE/"inventory156.py"),
                                            months=result,common=common),indent=2))


if __name__=="__main__":
    run()
