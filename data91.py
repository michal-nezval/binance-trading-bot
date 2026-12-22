"""Archiv hodinových svíček Binance Spot pro pokus 91 (všechny páry USDT a USDC včetně zrušených)."""
import argparse, concurrent.futures as cf, hashlib, io, json, re, threading, time, zipfile
from pathlib import Path
import urllib.parse
import requests

ROOT = Path(__file__).resolve().parent / "data" / "trend91"
BUCKET = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
LOCAL = threading.local()


def session():
    if not hasattr(LOCAL, "s"):
        LOCAL.s = requests.Session()
    return LOCAL.s


def get(url, tries=5, missing=False):
    for k in range(tries):
        try:
            r = session().get(url, timeout=30)
            if r.status_code == 404 and missing:
                return None
            r.raise_for_status()
            return r.content
        except requests.RequestException:
            if k == tries - 1:
                raise
            time.sleep(1.5 ** k)


def listing(prefix, delimiter="/"):
    """Seznam podsložek, nebo souborů s velikostí."""
    marker, dirs, files = "", [], []
    while True:
        q = urllib.parse.urlencode({"delimiter": delimiter, "prefix": prefix, "marker": marker})
        x = get(f"{BUCKET}?{q}").decode()
        dirs += re.findall(r"<CommonPrefixes><Prefix>(.*?)</Prefix>", x)
        files += re.findall(r"<Key>(.*?)</Key>", x)
        if "<IsTruncated>true" not in x:
            return dirs, files
        marker = re.search(r"<NextMarker>(.*?)</NextMarker>", x)
        marker = marker.group(1) if marker else (files or dirs)[-1]


def fetch(key):
    out = ROOT / "zip" / Path(key).name
    if out.exists():
        return 0
    want = get(f"{BUCKET}/{key}.CHECKSUM").decode().split()[0]
    body = get(f"{BUCKET}/{key}")
    if hashlib.sha256(body).hexdigest() != want:
        raise ValueError(f"kontrolní součet {key}")
    tmp = out.with_suffix(".part")
    tmp.write_bytes(body)
    tmp.replace(out)
    return len(body)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--daily-month", default="2026-12")
    p.add_argument("--workers", type=int, default=48)
    a = p.parse_args()
    (ROOT / "zip").mkdir(parents=True, exist_ok=True)
    dirs, _ = listing("data/spot/monthly/klines/")
    pairs = sorted(d.split("/")[-2] for d in dirs)
    pairs = [x for x in pairs if x.endswith(("USDT", "USDC"))]
    print("páry", len(pairs), flush=True)
    keys = []
    with cf.ThreadPoolExecutor(a.workers) as ex:
        jobs = [ex.submit(listing, f"data/spot/monthly/klines/{x}/1h/") for x in pairs]
        jobs += [ex.submit(listing, f"data/spot/daily/klines/{x}/1h/{x}-1h-{a.daily_month}") for x in pairs]
        for j in cf.as_completed(jobs):
            keys += [k for k in j.result()[1] if k.endswith(".zip")]
    keys.sort()
    (ROOT / "keys.json").write_text(json.dumps(keys))
    print("soubory", len(keys), flush=True)
    done, size, bad, t0 = 0, 0, [], time.time()
    with cf.ThreadPoolExecutor(a.workers) as ex:
        jobs = {ex.submit(fetch, k): k for k in keys}
        for j in cf.as_completed(jobs):
            done += 1
            try:
                size += j.result()
            except Exception as e:
                bad.append((jobs[j], str(e)))
            if done % 2000 == 0:
                print(done, round(size / 1e6), "MB", round(time.time() - t0), "s", len(bad), flush=True)
    (ROOT / "bad.json").write_text(json.dumps(bad))
    print("hotovo", done, round(size / 1e6), "MB", "chyby", len(bad), flush=True)


if __name__ == "__main__":
    main()
