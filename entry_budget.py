"""First observed buy attempt for each forward paper signal, in fee-inclusive USDT."""
import math
from market import utc
from report import save_csv

HEADER=("observed_utc account asset kind requested guarded reserve turnover depth spread_bp "
        "executable first_paid limiting_factor observed_ms")


def describe(asset,kind,requested,guarded,reserve,turnover,depth,spread,max_spread,cost,paid):
    caps=(("Plán",requested),("Omezení velikosti",guarded),("Rezerva",reserve*cost),
          ("Obrat",turnover*cost),("Hloubka",depth*cost))
    if not all(0<=x<math.inf for _,x in caps) or not 0<=paid<math.inf or not 0<=spread<1:
        raise ValueError("Invalid paper allocation")
    factor,amount=min(caps,key=lambda x:x[1])
    if spread>max_spread:
        factor,amount="Rozpětí",0.
    elif amount<10*cost:
        factor,amount="Pod minimem",0.
    elif not paid:
        factor,amount="Bez plnění",0.
    if not math.isclose(paid,amount,abs_tol=1e-7):
        raise ValueError("First paper purchase does not match observed limits")
    return [asset,kind,*(x for _,x in caps),spread*10000,amount,paid,factor]


def prepare(db):
    db.execute("CREATE TABLE IF NOT EXISTS paper_entry_budget("
               "t INTEGER,account INTEGER,asset TEXT,kind TEXT,requested REAL,guarded REAL,"
               "reserve REAL,turnover REAL,depth REAL,spread_bp REAL,executable REAL,paid REAL,"
               "factor TEXT,PRIMARY KEY(account,t,asset))")


def store(db,account,t,rows):
    if rows:
        prepare(db)
        db.executemany("INSERT INTO paper_entry_budget VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       ((t,account,*row) for row in rows))


def report(db,folder):
    rows=[[utc(t),*row,t] for t,*row in db.execute(
        "SELECT * FROM paper_entry_budget ORDER BY t DESC,account DESC,asset")]
    save_csv(folder/"entry-budget.csv",HEADER,rows)
    return rows[:18]
