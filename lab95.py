"""Společná laboratoř pokusu 95. Každá varianta se měří stejně a sama se zapíše do registru. Jen roky 2021 až 2024.

    lab = Lab()                                  # koš, výchozí skóre verze 94, nové tabulky
    oi = lab.daily("metrics", "oi")              # hodnota na konci dne, řádky a sloupce jako lab.p
    s = lab.mix({"x": skore}, .25)               # skóre 94 doplněné o nový příznak
    lab.trial("A", "nazev", lab.weights(s), "co se zkouší")
"""
import contextlib, fcntl, json, pickle, time
import numpy as np
import pandas as pd
import cross93 as x
import holdout93 as z
import model93 as m
import neutral94 as v
from nova95 import LAB, METRICS

FIELDS = {"metrics": METRICS, "premium": ("close", "mean"), "flow-perp": ("quote", "buy", "count"), "flow-spot": ("quote", "buy", "count")}
LIMIT = 12
FIRST = {"A": "2022-01-02"}


@contextlib.contextmanager
def slot(count=2):
    """Těžký výpočet (učení stromů) smí běžet nejvýš `count`krát současně."""
    files = [open(LAB / f"slot{i}.lock", "w") for i in range(count)]
    while True:
        for f in files:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                continue
            try:
                yield
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)
            return
        time.sleep(1)


def chance(diff, draws=10_000, block=20, seed=95):
    """Podíl blokových výběrů, ve kterých rozdíl proti verzi 94 není kladný."""
    a, rng = diff.to_numpy(), np.random.default_rng(seed)
    at = rng.integers(0, len(a), (draws, int(np.ceil(len(a) / block))))
    total = np.concatenate([[0], np.cumsum(np.concatenate([a, a[:block]]))])
    return float(((total[at + block] - total[at]).mean(1) <= 0).mean())


def compare(net, base):
    """Rozdíl denního výnosu při stejném kolísání jako základ. Ročně, po letech a pravděpodobnost náhody."""
    d = net * (base.std() / net.std()) - base
    return dict(rozdil=d.mean() * 365, nahoda=chance(d), **{f"r{y}": q.mean() * 365 for y, q in d.groupby(d.index.year)})


class Lab:
    def __init__(self, label="dev"):
        self.label = label
        file = LAB / f"lab-{label}.pkl"
        if not file.exists():                       # bez hodinových cen zabere zlomek paměti a načte se hned
            p, s, ok = v.build(label)
            p.sigma(), p.price(0), p.price(2)
            p.cube = None
            tmp = file.with_suffix(f".{time.time_ns()}")
            tmp.write_bytes(pickle.dumps((p, s, ok, v.betas(p.close, ok[60]))))
            tmp.replace(file)
        self.p, self.s, self.ok, self.beta = pickle.loads(file.read_bytes())
        self.sigma, self.any = self.p.sigma(), np.any(list(self.ok.values()), 0)
        self.base = self.weights(self.s)
        self.tables = {}

    def table(self, kind):
        """Hodinová tabulka (hodina, kontrakt, pole) a její první den."""
        if kind not in self.tables:
            meta = json.loads((LAB / f"{kind}-{self.label}.json").read_text())
            assert meta["names"] == self.p.names
            self.tables[kind] = np.load(LAB / f"{kind}-{self.label}.npy", mmap_mode="r"), pd.Timestamp(meta["start"])
        return self.tables[kind]

    def hourly(self, kind, field):
        """(den, hodina, kontrakt). Den d končí v lab.p.index[d], tedy v okamžiku rozhodnutí."""
        a, start = self.table(kind)
        a = np.asarray(a[..., FIELDS[kind].index(field)], float)
        a = a[:len(a) // 24 * 24].reshape(-1, 24, a.shape[1])
        out = np.full((self.p.n, 24, a.shape[2]), np.nan)
        i = int((start + pd.Timedelta(days=1) - self.p.index[0]).days)
        k = min(len(a), self.p.n - i)
        out[i:i + k] = a[:k]
        return out

    def daily(self, kind, field, how="last"):
        """Denní hodnota. U stavových údajů poslední hodina s hodinovou rezervou na zveřejnění, u toků součet dne."""
        a = self.hourly(kind, field)
        with np.errstate(all="ignore"):
            if how == "last":
                return pd.DataFrame(np.where(np.isfinite(a[:, 22]), a[:, 22], np.nan)).to_numpy()
            return np.where(np.isfinite(a).any(1), np.nansum(a, 1) if how == "sum" else np.nanmean(np.where(np.isfinite(a), a, np.nan), 1), np.nan)

    def rank(self, a, count=100):
        """Pořadí v koši od −0,5 do 0,5. Chybějící hodnota je střed."""
        return x.rank(a, self.ok[count])

    def mix(self, new, share=.25):
        """Skóre 94 s podílem nového příznaku nebo průměru příznaků (vyšší hodnota = očekávaný vyšší výnos)."""
        new = new if isinstance(new, dict) else {"x": new}
        out = {}
        for c, s in self.s.items():
            ok, extra = self.ok[c], np.mean([x.rank(a, self.ok[c]) for a in new.values()], 0)
            n = lambda a: x.rank(np.where(ok, a, np.nan), ok)
            out[c] = n((1 - share) * s + share * n(extra))
        return out

    def trees(self, extra=None, counts=v.COUNTS, drop=(), first="2021-01-01", fixed=True):
        """Skóre s novými příznaky přidanými do stromů, jinak přesně podle 94. Trvá několik minut, proto nejdřív jeden koš."""
        out = {}
        for c in counts:
            ok = self.ok[c]
            f = {k: a for k, a in {**x.features(self.p), **(extra or {})}.items() if k not in drop}
            r = m.ranks(self.p, f, ok)
            n = lambda a: x.rank(np.where(ok, a, np.nan), ok)
            with slot():
                b = m.blend(self.p, r, ok, first, True, (1, 3, 7))
            out[c] = n(n(m.fixed(r)) + b) if fixed else b
        return out

    def weights(self, s, neutral=True, smooth=.2):
        return v.weights(list(s.values()), [self.ok[c] for c in s], self.sigma, self.beta if neutral else None, smooth)

    def measure(self, w, base=None, first="2021-01-02", markets=x.MARKETS):
        base, rows = self.base if base is None else base, []
        for k in markets:
            e, b = x.evaluate(self.p, w, k, first), x.evaluate(self.p, base, k, first)
            q, t = x.stats(e), v.tilt(self.p, self.ok[60], e.net)
            rows.append(dict(market=k.label, rocne=q["cagr"], sharpe=q["sharpe"], sharpe94=x.stats(b)["sharpe"], dd=q["dd"], dd94=x.stats(b)["dd"], obrat=q["obrat"],
                             beta=t["beta"], alfa=t["alfa"], t=t["t"], **compare(e.net, b.net), korelace=float(np.corrcoef(e.net, b.net)[0, 1])))
        return pd.DataFrame(rows)

    def trial(self, track, name, w, note="", base=None):
        """Změří variantu a zapíše ji do registru. Každý směr má nejvýše 12 variant, stejný název se počítá jen jednou."""
        assert self.label == "dev", "výběr jen na vývojovém období"
        with open(LAB / "registry.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            log = LAB / "registry.jsonl"
            seen = {r["name"] for r in map(json.loads, log.read_text().splitlines()) if r["track"] == track} if log.exists() else set()
            if len(seen | {name}) > LIMIT:
                raise SystemExit(f"Směr {track} vyčerpal {LIMIT} variant.")
            y = self.measure(w, base, FIRST.get(track, "2021-01-02"))
            with open(log, "a") as f:
                f.write(json.dumps(dict(track=track, name=name, note=note, at=time.strftime("%F %T"), rows=y.round(5).to_dict("records")), ensure_ascii=False) + "\n")
        np.savez_compressed(LAB / f"trial-{track}-{name}.npz", w=w.astype("f4"))
        with pd.option_context("display.width", 250, "display.max_columns", 40):
            print(track, name, "|", note)
            print(y.round(3).to_string(index=False), flush=True)
        return y


if __name__ == "__main__":
    lab = Lab()
    print(lab.measure(lab.base).round(3).to_string())
