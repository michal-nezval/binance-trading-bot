"""Out-of-month forecast errors and an unattainable hindsight bound for isolated exits."""
from collections import defaultdict
import csv
import math

from exit_learning import OUT,REF,AGES,RULES
from report import save_csv


def read(path):
    with path.open(encoding="utf-8") as file:
        rows=csv.DictReader(file)
        if len(set(rows.fieldnames))!=len(rows.fieldnames):
            raise ValueError("Ambiguous columns in "+str(path))
        return list(rows)


def errors(records):
    for r in records:
        if r["score"]:
            if not r["last_training_entry_utc"] or r["last_training_entry_utc"][:7]>=r["day"][:7]:
                raise ValueError("Overlapping train and evaluation months")
        elif any(int(r[k]) for k in ("mean","model","guard")):
            raise ValueError("Untrained early sale")
    for age in (0,*AGES):
        group=[r for r in records if not age or int(r["age"])==age]
        sample=[r for r in group if r["score"]]
        def rmse(key):
            return 10000*math.sqrt(math.fsum((float(r[key])-float(r["benefit"]))**2
                                            for r in sample)/len(sample))
        yield [age,len(group),len(sample),rmse("forecast_mean"),rmse("score")]


def bound(original,choices,flags,year):
    """Keep the original buy, including its amount. Choose one exit at most per day."""
    days=sorted(d for d in original if d.startswith(year) and float(original[d]["paid"])>0)
    if not days:
        raise ValueError("Missing original trades")
    basis=math.fsum(float(original[d]["net"]) for d in days)
    oracle=math.fsum(max([0.,*choices.get(day,{}).values()]) for day in days)
    nets=[basis+math.fsum(choices.get(d,{}).get(flags.get((d,key)),0.) for d in days) for key in RULES]
    return [year or "full",len(days),sum(d in choices for d in days),*nets,basis+oracle]


def run():
    scores=[r for r in read(OUT/"scores.csv") if r["day"]<"2026-12"]
    evaluations=list(errors(scores))
    flags={}
    for r in scores:
        for rule in RULES:
            if int(r[rule]):
                key=r["day"],rule
                if key in flags:
                    raise ValueError("More than one decision for a trade")
                flags[key]=int(r["age"])
    labels=read(OUT/"labels.csv")
    fixed=[r for r in read(REF/"matched.csv") if r["rule"]=="original"]
    oracle=[]
    for market in ("normal","thin"):
        original={r["day"]:r for r in fixed if r["market"]==market}
        choices=defaultdict(dict)
        for r in labels:
            if r["market"]!=market:
                continue
            d,age=r["day"],int(r["age"])
            ref=original[d]
            if r["pair"]!=ref["pair"] or not math.isclose(float(r["paid"]),float(ref["paid"]),abs_tol=1e-8):
                raise ValueError("Different entry for timing bound")
            if age in choices[d] or age not in AGES:
                raise ValueError("Invalid exit opportunity")
            choices[d][age]=float(r["paid"])*float(r["benefit"])
        if market=="normal" and sum(map(len,choices.values()))!=len(scores):
            raise ValueError("Incomplete evaluation")
        for year in ("","2022","2023","2024","2025","2026"):
            result=bound(original,choices,flags,year)
            oracle.append([market,*result])
            print(market,*[round(x,3) if isinstance(x,float) else x for x in result])
        single={r["rule"]:float(r["net"]) for r in read(REF/"isolated.csv") if r["market"]==market}
        for key in ("original","hour"):
            if not math.isclose(oracle[-6][4+RULES.index(key)],single[key],abs_tol=1e-7):
                raise ValueError("Fixed exit control and matched sales disagree")
    save_csv(OUT/"errors.csv","age opportunities predictions mean_rmse_bp model_rmse_bp",evaluations)
    save_csv(OUT/"bounds.csv","market period trades opportunities "+" ".join(RULES)+" hindsight_only",oracle)


if __name__=="__main__":
    run()
