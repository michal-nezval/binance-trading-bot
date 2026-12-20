"""Causal weekly profit protection for the supplemental orders of accounts 20 and 21."""
import math
import statistics

from book_stress import profile,engine
from daily_switch import evaluate
from engine import CAPITAL
from exits import MARKETS
from market import STEP,utc
from midnight_profit import cases
from prior_size import sizing
from report import save_csv
from spot_archive import DAY
from trend_risk import OUT as ROOT,prepare,policy
from weekly_session import attribution
from weekly_trend import components
from weekly_trend_audit import read
from weekly_windows import gaps

OUT=ROOT/"weekly"
RULES=("original","own_cooldown","lock_trend","lock_all","room","settled_room","room_only","negative")
ROOM=.00125  # 10% loss on a 1.25% position, including an allowance for costs and gaps.


def allow(rule,kind,opening,cash):
    if rule not in RULES or kind not in ("extra","impulse") or not (0<opening<math.inf and 0<cash<math.inf):
        raise ValueError("Invalid profit protection inputs")
    if rule in ("original","own_cooldown"):
        return True
    change=cash-opening
    room=change>=opening*ROOM
    if rule=="lock_all":
        return change<=0
    if kind=="extra":
        return True
    if rule=="lock_trend":
        return change<=0
    if rule=="negative":
        return change<0
    if rule=="room":
        return change<=0 or room
    if rule=="settled_room":
        return change<0 or room
    return room


def protect(rule,audit):
    def gate(t,kind,opening,cash):
        if t%DAY!=STEP:
            raise ValueError("Expected decision at 00:15 UTC")
        allowed=allow(rule,kind,opening,cash)
        audit.append([utc(t),kind,opening,cash,cash/opening-1,int(allowed)])
        return allowed
    return gate


def compare(base,weeks):
    if [r[0] for r in weeks]!=[r[0] for r in base]:
        raise ValueError("Different weeks")
    new=sum(b[6]>0>=a[6] for a,b in zip(base,weeks))
    lost=sum(a[6]>0>=b[6] for a,b in zip(base,weeks))
    return [new,lost]


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    refs={(r["period"],r["market"],r["rule"]):r for r in read("summary",ROOT)}
    params=profile()
    rows,trades,decisions,weekly=[],[],[],[]
    for label,left,right,plan,trend,bars,data,names,origin in cases():
        if label=="december":
            break
        if label!="recent":
            targets,flags=prepare(plan,data,names,origin,bars)
        for mode in MARKETS[:2]:
            book="stress" if mode.label=="thin" and label!="2021" else "original"
            executor=engine(book,params,{},trend,[])
            for rule in RULES:
                options=policy(plan,targets,flags,"original" if rule=="original" else "own_cooldown")
                parts,decided=[],[]
                stats,log=evaluate(plan,trend,bars,mode,left,right=right,parts=parts,
                                   size_rule=sizing("half_evening",set()),base_executor=executor,
                                   extra_executor=executor,week_filter=protect(rule,decided),**options)
                if stats[9] or stats[10]:
                    raise ValueError("Incomplete liquidation")
                strategy,detail=components(parts,log)
                weeks=list(attribution(log,left,right))
                main=[(r[0],r[2],r[3]) for r in log if not r[1]]
                regular=[r[0] for r in log if r[1] and r[5] and strategy[r[0]]=="extra"]
                if rule in ("original","own_cooldown"):
                    ref=refs[label,mode.label,rule]
                    for x,k in ((stats[3],"net"),(stats[5],"dd"),(detail[-2],"trend_pnl"),
                                (sum(r[6]>0 for r in weeks),"wins")):
                        if not math.isclose(x,float(ref[k]),abs_tol=1e-8):
                            raise ValueError("Baseline mismatch "+k)
                if rule=="original":
                    orders,dates,base=main,regular,weeks
                if main!=orders or (rule!="lock_all" and regular!=dates):
                    raise ValueError("Changed protected dates")
                prefix=[label,mode.label,rule]
                vs=[CAPITAL*(stats[3]-float(refs[label,mode.label,k]["net"])) for k in RULES[:2]]
                rows.append([*prefix,stats[3],stats[4] if label!="2021" else "",stats[5],stats[6],
                             len(weeks),sum(w[6]>0 for w in weeks),sum(w[1]=="idle" for w in weeks),
                             *compare(base,weeks),statistics.median(w[-1] for w in weeks),
                             sum(w[-1]>=.001 for w in weeks),sum(x[2]>168 for x in gaps(log)),*vs,
                             sum(not x[-1] for x in decided),*detail])
                trades.extend([*prefix,*r,strategy[r[0]] if r[1] else "base"] for r in log)
                decisions.extend([*prefix,*r] for r in decided)
                weekly.extend([*prefix,*r] for r in weeks)
                if mode.label=="normal":
                    print(*prefix,rows[-1][8],detail[-5],round(detail[-2],2),round(vs[0],2),flush=True)
        save_csv(OUT/"summary.csv","period market rule net cagr dd extra_net weeks wins idle added lost median "
                 "ten_bp gaps vs20 vs21 skipped "+" ".join(f"{k}_{m}" for k in ("primary","midnight","trend")
                 for m in ("days","wins","net","pnl","ex3")),rows)
        save_csv(OUT/"trades.csv","period market rule day extra pair entry sale paid reason unsold pnl kind",trades)
        save_csv(OUT/"decisions.csv","period market rule slot kind opening cash change allowed",decisions)
        save_csv(OUT/"weeks.csv","period market rule monday kind main_trades extra_trades primary_pnl "
                 "extra_pnl pnl net",weekly)


if __name__=="__main__":
    run()
