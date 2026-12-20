"""Forward-only midnight entry and first-hour review for paper account 22."""
import json

from market import HOUR, utc
from report import save_csv
from weekly_policy import DYNAMIC, MIDNIGHT

MINUTE = 60_000
EARLY_EXIT = "Ztráta po hodině"
REASONS = {
    "pass": "Hloubka roste, nejlepší nabídka neklesá",
    "weak": "Nepotvrzená poptávka",
    "missing": "Chybí tři navazující snímky",
    "exit": "Ztráta po hodině · prodej od dalšího snímku",
    "hold": "Po hodině bez čisté ztráty",
    "late": "Zmeškaná hodinová kontrola",
    "thin": "Nelze ocenit celou pozici",
}
TABLE = """CREATE TABLE IF NOT EXISTS dynamic_checks(
    t INTEGER, asset TEXT, phase TEXT, anchor INTEGER, result TEXT, seq INTEGER,
    samples TEXT, qty REAL, cost REAL, net REAL, PRIMARY KEY(t,asset,phase))"""


def remember(state, books, now):
    """Keep the last observation in each pre-entry minute across restarts."""
    due = state.get("due", 0)
    if not state.get("evening") or not due - 3*MINUTE <= now < due:
        return
    asset, = state["targets"]
    snap = books[asset]
    samples = state.setdefault("book_samples", {})
    if samples.get("due") != due or samples.get("asset") != asset:
        samples = state["book_samples"] = dict(due=due, asset=asset, rows={})
    samples["rows"][str((due-now-1)//MINUTE)] = [
        now, snap.time, snap.update_id, snap.bids[0][0], snap.depth(snap.bids)]


def classify(samples, due, snap):
    if len(samples) != 3:
        return "missing"
    for i, (observed, book_time, seq, bid, depth) in enumerate(samples):
        begin = due - (3-i)*MINUTE
        if not (begin <= observed < begin+MINUTE and book_time < snap.time
                and seq < snap.update_id and bid > 0 and depth > 0):
            return "missing"
        if i:
            prev = samples[i-1]
            if not (30_000 <= observed-prev[0] <= 90_000 and book_time > prev[1] and seq > prev[2]):
                return "missing"
    if all(b[4] > a[4] and b[3] >= a[3] for a,b in zip(samples,samples[1:])):
        return "pass"
    return "weak"


def gate(db, state, asset, snap, now):
    pending = state.pop("book_samples", {})
    rows = []
    if pending.get("asset") == asset and pending.get("due") == state["due"]:
        rows = [pending["rows"][k] for k in ("2","1","0") if k in pending["rows"]]
    result = classify(rows, state["due"], snap)
    db.execute(TABLE)
    db.execute("INSERT INTO dynamic_checks VALUES(?,?,?,?,?,?,?,NULL,NULL,NULL)",
               (now,asset,"entry",state["due"],result,snap.update_id,json.dumps(rows)))
    return result


def review(db, state, books, now, sweep, proceeds_factor):
    """Run after settlement. An exit decision cannot consume its observation book."""
    for asset, pos in state["positions"].items():
        if "take" not in pos or pos.get("reviewed") or pos.get("reason") or pos.get("switch"):
            continue
        elapsed = now - pos["entry"]
        if elapsed < HOUR:
            continue
        snap = books[asset]
        net = None
        if elapsed > HOUR + 2*MINUTE:
            result = "late"
        else:
            qty, value = sweep(snap.bids, pos["qty"], False)
            if qty < pos["qty"] - 1e-12:
                result = "thin"
            else:
                net = value * proceeds_factor
                result = "exit" if net < pos["cost"] else "hold"
        if result == "exit":
            pos["review_steps"] = 5
        if result != "thin" or elapsed == HOUR + 2*MINUTE:
            pos["reviewed"] = result
        db.execute(TABLE)
        db.execute("INSERT INTO dynamic_checks VALUES(?,?,?,?,?,?,?,?,?,?)",
                   (now,asset,"hour",pos["entry"],result,snap.update_id,
                    json.dumps(snap.bids),pos["qty"],pos["cost"],net))


def report(db, folder, states):
    db.execute(TABLE)
    raw = db.execute("SELECT * FROM dynamic_checks ORDER BY t DESC,asset").fetchall()
    save_csv(folder/"weekly-dynamic-checks.csv",
             "observed_utc asset phase anchor_ms result book_id samples qty cost net_if_sold observed_ms",
             ([utc(t),*r,t] for t,*r in raw))
    recent = [[utc(t),a,REASONS[k],None if net is None else net-cost]
              for t,a,_,_,k,_,_,_,cost,net in raw[:12]]
    start = states[DYNAMIC]["start"]
    baseline = db.execute("SELECT equity FROM paper_equity WHERE account=? AND t=?",
                          (MIDNIGHT,start)).fetchone()
    now = states[MIDNIGHT]["risk"]["mark"]
    return dict(recent=recent, reference=now/baseline[0]-1 if baseline and baseline[0] and now is not None else None)
