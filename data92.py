"""Hodinové svíčky a sazby financování perpetualů USDT-M pro pokus 92."""
import concurrent.futures as cf, json, time
from pathlib import Path
from data91 import BUCKET, ROOT, get, listing
import hashlib


def fetch(key):
    out = ROOT / "perp" / key.split("/")[4] / Path(key).name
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


def main(workers=64):
    for x in ("klines", "fundingRate"):
        (ROOT / "perp" / x).mkdir(parents=True, exist_ok=True)
    dirs, _ = listing("data/futures/um/monthly/fundingRate/")
    pairs = sorted(d.split("/")[-2] for d in dirs)
    pairs = [x for x in pairs if x.endswith("USDT")]
    print("kontrakty", len(pairs), flush=True)
    keys = []
    with cf.ThreadPoolExecutor(workers) as ex:
        jobs = [ex.submit(listing, f"data/futures/um/monthly/fundingRate/{x}/") for x in pairs]
        jobs += [ex.submit(listing, f"data/futures/um/monthly/klines/{x}/1h/") for x in pairs]
        for j in cf.as_completed(jobs):
            keys += [k for k in j.result()[1] if k.endswith(".zip")]
    keys.sort()
    (ROOT / "keys92.json").write_text(json.dumps(keys))
    print("soubory", len(keys), flush=True)
    done, size, bad, t0 = 0, 0, [], time.time()
    with cf.ThreadPoolExecutor(workers) as ex:
        jobs = {ex.submit(fetch, k): k for k in keys}
        for j in cf.as_completed(jobs):
            done += 1
            try:
                size += j.result()
            except Exception as e:
                bad.append((jobs[j], str(e)))
            if done % 2000 == 0:
                print(done, round(size / 1e6), "MB", round(time.time() - t0), "s", len(bad), flush=True)
    print("hotovo", done, round(size / 1e6), "MB", "chyby", bad[:5], len(bad), flush=True)


if __name__ == "__main__":
    main()
