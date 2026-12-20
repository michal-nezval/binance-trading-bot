"""Attribute realized simulations to price movement, fees and slippage."""
import csv
import math
from micro import OUT, PANELS, CASES
from minute_audit import timestamp, MINUTE
from market import STEP
from engine import CAPITAL, Costs
from report import save_csv


def rows(path):
    with path.open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def costs(row,slip):
    c=Costs(slip=slip)
    buy=float(row["qty"])*float(row["vwap"])
    paid=float(row["paid"])
    net=float(row["pnl"])
    sell=(paid+net)/c.sell
    slip_cost=(buy+sell)*slip
    fees=(buy*(1+slip)+sell*(1-slip))*c.fee
    gross=sell-buy
    if not math.isclose(net,gross-fees-slip_cost,abs_tol=1e-7):
        raise ValueError("Cash attribution mismatch")
    return gross,fees,slip_cost,net


def build():
    discrepancies={(r["asset"],timestamp(r["time_utc"])) for r in rows(OUT/"differences.csv")}
    output=[]
    for panel in [*PANELS,"market","market_recent"]:
        folder=OUT/panel
        daily=rows(folder/"daily.csv")
        for summary in rows(folder/"summary.csv"):
            label=summary["case"]
            market=panel.startswith("market")
            window=1455 if (label.startswith("hour") if market else CASES[label].rolling) else 61
            slip=.002 if label.endswith("thin") else .0005
            trades=rows(folder/(label+".csv"))
            totals=[0.]*4
            touched=0
            affected_days=set()
            for r in trades:
                totals=[x+y for x,y in zip(totals,costs(r,slip))]
                start=timestamp(r["signal_utc"])-(window-1)*MINUTE
                end=timestamp(r["exit_utc"])+MINUTE
                if any(start<t+STEP and t<end and (market or r["asset"]==a)
                       for a,t in discrepancies):
                    touched+=1
                    affected_days.add(r["entry_utc"][:10])
            if not math.isclose(totals[-1]/CAPITAL,float(summary["net"]),abs_tol=1e-8):
                raise ValueError("Daily returns and ledger disagree")
            # Sensitivity only. Do not feed this retrospective exclusion to the bot.
            previous=CAPITAL
            clean=1.
            for r in daily:
                equity=float(r[label])
                if r["day_utc"] not in affected_days:
                    clean*=equity/previous
                previous=equity
            output.append([panel,label,len(trades),*totals,touched,len(affected_days),clean-1])
    save_csv(OUT/"attribution.csv","panel model trades gross_usdt fees_usdt slip_usdt net_usdt overlap days_removed ex_overlap",output)


if __name__=="__main__":
    build()
