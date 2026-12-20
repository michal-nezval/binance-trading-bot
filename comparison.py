"""Build the offline comparison of intraday execution assumptions."""
import csv
import json
from pathlib import Path
from report import atomic, save_csv
from walkforward import OUT, EVAL, END, SIZING, offset, ORIGIN, STEP
from market import utc


def rows(path):
    with path.open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def build():
    models = {"volume":"Obrat 4×", "peers":"Koš bez rezervy", "reserve":"Koš a rezerva",
              "size35":"35 % na pár", "size50":"50 % na pár", "size95":"95 % na pár",
              "cap50":"50 % · limit 0,5 %", "cap25":"50 % · limit 0,25 %"}
    dates = [utc(ORIGIN+i*STEP)[:10] for i in range(offset(EVAL),offset(END),96)]
    data, summary = {}, []
    for panel in ("main","control"):
        folder = OUT/panel
        data[panel] = {}
        for key,label in models.items():
            raw = rows(folder/(key+"-event_days.csv"))
            w,cap,q = SIZING.get(key,(.20,.60,0))
            for row in rows(folder/(key+"-execution.csv")):
                case = row["scenario"]
                if not case.startswith(("adaptive","reserve")):
                    continue
                total,dd,ex3 = [float(row[k]) for k in ("return","minute_dd","ex3")]
                cagr = (1+total)**(365.2425/len(dates))-1
                residual = int(row["residual_count"])
                series = {r["day_utc"]:float(r["equity"]) for r in raw if r["scenario"]==case}
                data[panel].setdefault(case,[]).append(
                    [key,label,cagr,dd,total,ex3,residual,series,w,cap,q])
                summary.append([panel,case,key,w,cap,q,cagr,dd,total,ex3,residual,len(series)])
    save_csv(OUT/"comparison.csv",
             "basket case model weight exposure quartile_fraction cagr minute_dd total ex3 unfinished days",
             summary)
    template = Path(__file__).with_name("comparison.html").read_text(encoding="utf-8-sig")
    atomic(OUT/"index.html",template.replace("__SERIES__",json.dumps([dates,data],allow_nan=False)))


if __name__=="__main__":
    build()
