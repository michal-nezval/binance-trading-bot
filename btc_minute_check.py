"""Verify the BTC lead series separately from the four markets eligible for purchases."""
from pathlib import Path

from micro_integrity import compare
from minute_spot import START,END,ROOT
from report import save_csv
from spot_archive import months

OUT=Path("reports/daily/btc-lead")


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    audit=[]
    differences=[]
    for month in months(START,END):
        count,rows=compare("BTC",month)
        digest=(ROOT/f"BTCUSDT-1m-{month}.zip.CHECKSUM").read_text().split()[0]
        audit.append([month,digest,count,len(rows)])
        differences.extend(rows)
    save_csv(OUT/"differences.csv","asset time_utc field minute_sum quarter relative_difference",differences)
    save_csv(OUT/"archives.csv","month sha256 quarters differences",audit)
    print(len(audit),"months",sum(r[2] for r in audit),"quarters",len(differences),"differences")
    print(sorted({r[1][:10] for r in differences}))


if __name__=="__main__":
    run()
