"""Verify weekly spacing and returns in the two shorter extensions of the archive."""
from daily_switch import schedule
from december_check import prices,book,BOUNDARY,END
from exits import MARKETS
from market import utc
from report import save_csv
from selloff_2021 import prepare
from weekly_windows import RULES,FIELDS,OUT,replay


def samples():
    base,trend,bars,evening,_,left,right=prepare(True)
    yield left,right,list(schedule(base,evening,True)),trend,bars
    data=prices(False)
    bars,evening={},[]
    for t,((o,series),) in book(data,False):
        bars[o.pair,t]=series
        evening.append(o)
    yield BOUNDARY,END,list(schedule({},evening,True)),{},bars


def run():
    rows=[]
    for left,right,plan,trend,bars in samples():
        for mode in MARKETS[:2]:
            for name in RULES:
                values,_=replay(plan,trend,bars,mode,None,name,left,right)
                rows.append([mode.label,"original",name,utc(left)[:10],utc(right)[:10],*values])
                print(mode.label,name,utc(left)[:10],values[0],*(f"{v:+.3%}" for v in
                      (values[1],values[2],values[4])),*values[5:9],values[-2:],flush=True)
    save_csv(OUT/"extensions.csv",FIELDS.rsplit(" ",2)[0],rows)


if __name__=="__main__":
    run()
