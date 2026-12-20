"""Dry run daily verification on an already published date in an isolated folder."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from contextlib import closing
import json
import numpy as np
import observe86 as o
import settle86 as s


def main():
    day = o.stamp("2026-12-19")
    models = o.load()
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        with patch.multiple(s,ROOT=root,ARCHIVE=root/"files",RESULTS=root/"days",OUT=root,START=day), \
                patch.multiple(o,ROOT=root,START=day):
            hashes = {}
            raw = np.stack([np.concatenate([s.candles(t,a,hashes) for t in (day-o.DAY,day)]) for a in o.ASSETS])
            with closing(o.database()) as db:
                for i in range(o.LAST):
                    at = day+i*o.STEP
                    values,signature = o.decision(raw[:,max(0,i-4)*15:(96+i)*15],i,models)
                    o.record(db,at,at+1,at+2,values,signature)
            o.check(s.settle(day+o.DAY,models)=="settled 2026-12-19","Missing settlement")
            o.check(s.settle(day+o.DAY,models)=="current","Day repeated")
            row, = s.history()
            o.check(len(row["observations"])==o.LAST and not row["gaps"] and not row["mismatch"],"Day mismatch")
            print("Isolated 2026-12-19",len(hashes),len(row["observations"]),row["mismatch"],flush=True)
            # Always check the public daily trade path, even if the trial day had no proposals.
            f = s.archive("2026-12-19","ADA","trades")
            x = s.tape(f,raw[o.ASSETS.index("ADA"),1440:])
            print("Verified",len(x),"ADA prints",flush=True)


if __name__=="__main__":
    main()
