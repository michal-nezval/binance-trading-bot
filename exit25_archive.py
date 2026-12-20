"""Extend the three-market order-flow comparison to every first day of 2026."""
from concurrent.futures import ThreadPoolExecutor
from archive25 import EXTRA, DATE, MARKETS, MINUTES, checked
from dynamic_archive import download,path

NEW=EXTRA+(DATE,)


def acquire(pair):
    day,asset=pair
    checked(asset,day,download=True)
    key=day,asset+"USDT"
    for _ in range(2):
        download(key,MINUTES)
        if path(*key,MINUTES).is_file():
            return True
    return False


if __name__=="__main__":
    jobs=[(d,a) for d in NEW for a in MARKETS]
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(acquire,jobs))
    print("Available pairs",sum(results),"/",len(jobs))
    if not all(results):
        raise SystemExit(1)
