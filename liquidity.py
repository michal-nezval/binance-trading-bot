"""Independent forward-only simulator. A snapshot is an estimate, never a guaranteed fill."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import math
import statistics
import time

import market
import daily_policy
import daily_calendar
import weekly_policy
import depth_study
import depth_context
import entry_budget
import entry_stops
import book_dynamics
from engine import CAPITAL
from market import STEP, utc
from report import save_csv
from reversal import Plan, VOLUME_SHARE
from flow import current_signal, WINDOW, MULTIPLE
from spot_archive import ASSETS, DAY
from technicals import rsi_weight, guarded_budget
from risk_policy import record_stop,reduced_today
from trend_shape import favor_weights
from staging import tranche

RULES = Plan()
MAX_SPREAD = .0008
MAX_IMPACT = .001
DEPTH_SHARE = .10   # 10% of visible depth on the thinner side within 10 bp
FEE = RULES.costs.fee
BUFFER = RULES.costs.slip  # additional latency buffer after walking depth


def levels(rows, side):
    if not isinstance(rows,list) or not rows or len(rows)>100:
        raise ValueError("Chybná hloubka knihy.")
    out=[]
    for row in rows:
        if not isinstance(row,list) or len(row)!=2:
            raise ValueError("Chybí úroveň knihy.")
        price,qty = map(float,row)
        if not (0 < price < math.inf and 0 < qty < math.inf):
            raise ValueError("Neplatná cena nebo objem.")
        if out and side*(price-out[-1][0]) <= 0:
            raise ValueError("Neuspořádaná kniha.")
        out.append((price,qty))
    return out


def sweep(rows, amount, buy):
    """Buy for a quote budget, or sell up to a base quantity. Never extrapolate depth."""
    qty = value = 0.
    for p,q in rows:
        take = min(q,amount/p if buy else amount)
        qty += take
        value += take*p
        amount -= take*p if buy else take
        if amount <= 1e-12:
            break
    return qty,value


@dataclass
class Snapshot:
    asset: str
    time: int
    update_id: int
    bids: list
    asks: list
    volume: float
    taker: float
    trades: int
    low: float
    ratio: float | None = None
    due: int | None = None
    hourly: float = 0.
    reserve: float = 0.

    @property
    def mid(self):
        return (self.asks[0][0]+self.bids[0][0])/2

    @property
    def spread(self):
        return (self.asks[0][0]-self.bids[0][0])/self.mid

    def depth(self, rows):
        return sum(p*q for p,q in rows if abs(p/self.mid-1)<=MAX_IMPACT)

    def capacity(self):
        if self.spread > MAX_SPREAD:
            return 0.
        return min(self.volume/15*VOLUME_SHARE,
                   min(self.depth(self.asks),self.depth(self.bids))*DEPTH_SHARE)

    def metrics(self):
        return [self.asset,self.time,self.update_id,self.bids[0][0],self.asks[0][0],
                self.spread*10000,self.depth(self.bids),self.depth(self.asks),self.volume,
                self.taker/self.volume if self.volume else None,self.trades,self.capacity()]


def turnover_reserve(volumes):
    """Reserve from the 96 quarters preceding the last closed quarter."""
    if len(volumes)!=WINDOW+1 or not all(0<=v<math.inf for v in volumes):
        raise ValueError("Chybí údaje pro limit podle obratu.")
    return .01*statistics.quantiles(volumes[:-1],method="inclusive")[0]


def read(asset, boundary, cached=None):
    symbol = asset+"USDT"
    limit = 2 if cached is not None else WINDOW+2
    start = boundary-(limit-1)*STEP
    rows = market.get("klines",symbol=symbol,interval="15m",startTime=start,
                      endTime=boundary+STEP-1,limit=limit)
    bars = market.parse(rows,start)
    if len(bars)!=limit:
        raise ValueError("Chybí aktuální svíčka.")
    r = rows[-2]
    if any(len(x)<11 for x in rows[:-1]):
        raise ValueError("Chybí objem.")
    if cached is None:
        sequence = [(bar,float(x[7]),float(x[10])) for bar,x in zip(bars[:-1],rows[:-1])]
        hourly = bars[-2].close/bars[-6].close-1
        reserve=turnover_reserve([v for _,v,_ in sequence])
        cached = (*current_signal(asset,sequence),hourly,reserve)
    volume,taker,count = float(r[7]),float(r[10]),int(r[8])
    if not (0<=taker<=volume<math.inf and count>=0):
        raise ValueError("Chybný objem.")
    before = time.monotonic()
    raw = market.get("depth",symbol=symbol,limit=100)
    ts = int(time.time()*1000)
    if time.monotonic()-before > 5 or not isinstance(raw,dict) or not isinstance(raw.get("lastUpdateId"),int):
        raise ValueError("Neaktuální nebo neúplná kniha.")
    bids = levels(raw.get("bids"),-1)
    asks = levels(raw.get("asks"),1)
    if bids[0][0]>=asks[0][0]:
        raise ValueError("Křížení cen v knize.")
    return Snapshot(asset,ts,raw["lastUpdateId"],bids,asks,volume,taker,count,bars[-1].low,*cached)


def fill_buy(s, allocation):
    budget = min(s.capacity(),allocation/((1+FEE)*(1+BUFFER)))
    if budget < 10:
        return None
    qty,value = sweep(s.asks,budget,True)
    if not qty or value/qty > s.mid*(1+MAX_IMPACT) or value<budget-1e-7:
        return None
    return qty,value*(1+BUFFER)*(1+FEE)


def sale_quantity(pos, snapshot, t, staged):
    """Reserve time to unwind a position using only the currently visible liquidity."""
    if pos.get("reason")=="Stop-loss" or t>=pos["deadline"]:
        pos.setdefault("reason","Časový limit")
        return pos["qty"]
    if not staged:
        return 0.
    if pos.get("switch"):
        pos["reason"]="Uvolnění pro původní signál"
        count=pos.get("switch_steps",5)
        pos["switch_steps"]=max(1,count-1)
        return pos["qty"] if pos["deadline"]-t<=120_000 else pos["qty"]/count
    if "review_steps" in pos:
        pos["reason"]=book_dynamics.EARLY_EXIT
        count=pos["review_steps"]
        pos["review_steps"]=max(1,count-1)
        return pos["qty"]/count
    if pos.get("take") and (pos.get("profit_steps") or
                           (not pos.get("steps") and snapshot.bids[0][0]>=pos["take"])):
        pos["reason"]="Výběr zisku"
        if pos.get("quick_profit") and not pos.get("profit_steps"):
            # Decide once at the first qualifying snapshot. Every unit must have
            # visible demand at or above the target, within the ordinary book cap.
            eligible=math.fsum(q for p,q in snapshot.bids if p>=pos["take"])
            if eligible>=pos["qty"] and snapshot.capacity()>=pos["qty"]*snapshot.mid:
                pos["reason"]=daily_policy.QUICK_EXIT
                return pos["qty"]
        count=pos.get("profit_steps",5)
        pos["profit_steps"]=max(1,count-1)
        return pos["qty"] if pos["deadline"]-t<=120_000 else pos["qty"]/count
    capacity = min(snapshot.volume/15*VOLUME_SHARE,
                   snapshot.depth(snapshot.bids)*DEPTH_SHARE)/snapshot.mid
    requested, steps = tranche(pos["qty"],capacity,pos["deadline"]-t,
                               pos.get("steps",0),30 if pos.get("trend") or pos.get("early") else 0)
    if not steps:
        return 0.
    pos["steps"]=steps
    pos["reason"]="Postupný výstup"
    return requested


def retry_partial(state,a,s,t):
    """One fresh quote in the second minute, within the original cost and volume ceilings."""
    pos=state["positions"][a]
    retry=pos.get("retry")
    if not retry:
        return None
    boundary=pos["entry"]//STEP*STEP
    if pos.get("reason") or t>=boundary+120_000:
        del pos["retry"]
        return None
    if (t<boundary+60_000 or s.time<boundary+60_000 or s.time>=boundary+120_000
            or s.time<pos["entry"]+30_000 or s.update_id<=retry["id"]):
        return None
    del pos["retry"]
    fill=fill_buy(s,min(retry["left"],state["cash"]))
    if not fill:
        return [a,"SKIP",0,0,0,"Zbytek nákupu · objem, spread nebo hloubka"]
    qty,cost=fill
    pos["qty"]+=qty
    pos["cost"]+=cost
    revised=pos["cost"]/(1+FEE)/pos["qty"]*(1-RULES.stop)
    if revised>pos["stop"]:
        pos.update(prior_stop=pos["stop"],stop_raised=t,stop=revised)
    state["cash"]-=cost
    return [a,"BUY",qty,cost,None,"Doplnění nákupu ve druhé minutě"]


def settle(state, books, due_assets, t, stop_hits=(), *, staged=False, limits=None,trend=False,early=False,
           rsi_values=None,stop_days=None,recent=(),retry=False,evening=False,small_evening=False,audit=None,
           quick_profit=False,midnight=False,extension=False):
    """Apply observed quotes exactly once. No retroactive orders after downtime."""
    positions = state["positions"]
    events = []
    for a,pos in list(positions.items()):
        s = books[a]
        if a in stop_hits or s.bids[0][0] <= pos["stop"]:
            pos["reason"]="Stop-loss"
            pos.pop("retry",None)
        if s.update_id == pos.get("used"):
            continue
        requested = sale_quantity(pos,s,t,staged)
        if requested:
            qty,value = sweep(s.bids,requested,False)
            net = value*(1-BUFFER)*(1-FEE)
            state["cash"] += net
            basis = pos["cost"] * qty/pos["qty"]
            events.append([a,"SELL",qty,net,net-basis,pos["reason"]])
            if stop_days is not None and qty>0 and pos["reason"]=="Stop-loss":
                if pos.get("extension"):
                    state.setdefault("extension_stops",{})[a]=t//DAY
                else:
                    record_stop(stop_days,state.setdefault("stop_carry",{}),a,t//DAY)
            pos["qty"]-=qty
            pos["cost"]-=basis
            pos["used"]=s.update_id
            if pos["qty"]<1e-12:
                del positions[a]
        elif retry and pos.get("retry"):
            event=retry_partial(state,a,s,t)
            if event:
                events.append(event)
    if due_assets and not positions:
        opening_cash=state["cash"]
        allocation = opening_cash*min(RULES.cap/len(due_assets),RULES.per_asset)
        if rsi_values is not None:
            original={a:daily_policy.EVENING_WEIGHT if evening else rsi_weight(rsi_values[a],trend,len(due_assets))
                      for a in due_assets}
            weights=favor_weights(original,recent) if trend else original
        for a in due_assets:
            s = books[a]
            reduced=stop_days is not None and reduced_today(stop_days,state.get("stop_carry",{}),a,t//DAY)
            if rsi_values is not None:
                weight=weights[a]
                if reduced or (evening and small_evening):
                    weight*=.5
                cap=min(limits[a],s.volume*VOLUME_SHARE/15)
                allocation=guarded_budget(opening_cash,weight,cap,RULES.costs.buy)
            budget = allocation if limits is None else min(allocation,limits[a]*RULES.costs.buy)
            fill = fill_buy(s,budget)
            if audit is not None:
                kind="Doplňkový růst" if extension else "Půlnoc" if midnight else "Večer" if evening else "Růst" if trend else "Odraz"
                audit.append(entry_budget.describe(a,kind,opening_cash*weight,allocation,limits[a],
                             s.volume*VOLUME_SHARE/15,DEPTH_SHARE*min(s.depth(s.bids),s.depth(s.asks)),
                             s.spread,MAX_SPREAD,RULES.costs.buy,fill[1] if fill else 0.))
            if fill is None:
                events.append([a,"SKIP",0,0,0,"Objem, spread nebo hloubka"])
                continue
            qty,cost = fill
            state["cash"]-=cost
            positions[a]=dict(qty=qty,cost=cost,stop=(cost/(1+FEE)/qty)*(1-RULES.stop),
                              deadline=min(t//STEP*STEP+RULES.hold*STEP,(t//DAY+1)*DAY-STEP),
                              entry=t)
            if retry and t%STEP<60_000:
                left=min(budget,s.volume*VOLUME_SHARE/15*RULES.costs.buy)-cost
                if left>=10*RULES.costs.buy:
                    positions[a]["retry"]=dict(left=left,id=s.update_id)
            if trend:
                positions[a].update(trend=True,deadline=(t//DAY+1)*DAY-STEP)
            elif early:
                positions[a]["early"]=True
            reason="Týdenní růst" if trend else "Potvrzený signál"
            if evening:
                target=weekly_policy.EXTENSION_TAKE if extension else daily_policy.TAKE
                positions[a]["take"]=cost/RULES.costs.buy/qty*(1+target)
                if quick_profit:
                    positions[a]["quick_profit"]=True
                reason=daily_policy.MIDNIGHT_LABEL if midnight else daily_policy.LABEL
                if extension:
                    positions[a]["extension"]=True
                    reason=weekly_policy.EXTENSION_LABEL
                if midnight:
                    positions[a].update(deadline=(t//DAY+1)*DAY-STEP,early=True)
            if rsi_values is not None:
                if not evening:
                    reason+=f" · RSI {rsi_values[a]:.1f}"
                reason+=f" · limit {budget/opening_cash:.2%}"
                if weights[a]!=original[a]:
                    reason+=" · shoda 2 a 7 dní" if a in recent else " · jen týdenní růst"
                if evening and small_evening:
                    reason+=" · menší půlnoční nákup" if midnight else " · menší večerní nákup"
                elif reduced:
                    reason+=" · poloviční limit po stop-lossu"
            events.append([a,"BUY",qty,cost,None,reason])
    return events


def peer_targets(books, boundary):
    if boundary+STEP >= (boundary//DAY+1)*DAY - 4*STEP:
        return []
    average = statistics.mean(s.hourly for s in books.values())
    return [a for a,s in books.items() if (s.ratio or 0)>=MULTIPLE and
            (s.due==boundary+STEP or s.hourly-average<=-.04)]


def measure(state,books,events,now):
    """Mark liquidation value after consuming any same-snapshot sales exactly once."""
    used = {a:q for a,side,q,*_ in events if side=="SELL"}
    mark = state["cash"]
    for a,pos in state["positions"].items():
        bids=books[a].bids
        sold=used.get(a,0.)
        wanted=pos["qty"]+sold
        qty,value=sweep(bids,wanted,False)
        if qty < wanted-1e-12:
            mark=None
            break
        consumed=sweep(bids,sold,False)[1] if sold else 0.
        mark+=(value-consumed)*(1-BUFFER)*(1-FEE)
    risk=state.setdefault("risk",dict(start=now,peak=CAPITAL,worst=0.,missed=0))
    risk.update(mark=mark,drawdown=None)
    if mark is None:
        risk["missed"]+=1
    else:
        risk["peak"]=max(risk["peak"],mark)
        risk["drawdown"]=1-mark/risk["peak"]
        risk["worst"]=max(risk["worst"],risk["drawdown"])
    return risk


def account_step(db, books, now, account, seen, regime=None,indicators=None,*,entry_checks=None):
    """Update each account against the same snapshot inside one SQLite transaction."""
    boundary = now//STEP*STEP
    row = db.execute("SELECT state FROM liquidity WHERE id=?",(account,)).fetchone()
    state = json.loads(row[0]) if row else dict(cash=CAPITAL,positions={},start=now,decision=0)
    if now<=state.get("last_observation",-1):
        raise ValueError("Čas snímku se neposunul dopředu.")
    state["last_observation"]=now
    if any(s.update_id <= state.get("ids",{}).get(a,-1) for a,s in books.items()):
        raise ValueError("Kniha nebyla obnovena.")
    state["ids"] = {a:s.update_id for a,s in books.items()}
    priority=account in daily_policy.PRIORITY
    daily=account==13 or priority
    switching=5<=account<=12 or daily
    use_rsi=7<=account<=12 or daily
    use_peers=account==4 or switching
    if account in (2,3) or use_peers:
        # Remember only signals observed while running. The signal candle must
        # itself have started after inception of this independent experiment.
        momentum=(switching and regime is not None and bool(regime.leaders)
                  and (account<11 or regime.strong))
        if switching and regime is None:
            targets=[]
        elif momentum:
            targets=list(regime.leaders) if boundary%DAY==0 else []
        elif use_peers:
            targets=peer_targets(books,boundary)
        else:
            targets=[a for a in ASSETS if books[a].due==boundary+STEP]
        ready=regime is not None
        evening=False
        extension=False
        fallback_time=0 if account in weekly_policy.MIDNIGHT_ACCOUNTS else daily_policy.EVENING
        if (daily and regime is not None and not targets and boundary%DAY==fallback_time
                and state.get("signal_day")!=boundary//DAY):
            candidate=None
            if weekly_policy.eligible(db,account,boundary//DAY):
                candidate=daily_policy.laggard(db,boundary,account=account)
                ready=candidate in books
            elif account==weekly_policy.EXTENSION and regime.fast_leader:
                a=regime.fast_leader
                last=weekly_policy.last_purchase(db,account)
                if (last<boundary//DAY and
                        not reduced_today(state.get("extension_stops",{}),{},a,boundary//DAY)):
                    candidate=a
                    extension=True
                    ready=candidate in books
            if candidate in books:
                targets=[candidate]
                evening=True
                momentum=False
        if use_rsi and not all(indicators and a in indicators and 0<=indicators[a]<=100 for a in targets):
            targets=[]
            ready=False
        replace_evening=(priority and state.get("evening") and not evening
                         and state.get("signal_day")==boundary//DAY and boundary>=state["due"])
        if (targets and state["start"] <= boundary-STEP
                and (state.get("signal_day") != boundary//DAY or replace_evening)):
            if replace_evening:
                for pos in state["positions"].values():
                    if "take" in pos:
                        pos.update(switch=True,deadline=min(pos["deadline"],boundary+STEP))
            state.update(signal_day=boundary//DAY,targets=targets,due=boundary+STEP,seen=now)
            if switching:
                state["trend"]=momentum
            if daily:
                state["evening"]=evening
                if account==weekly_policy.EXTENSION:
                    state["extension"]=extension
            if 9<=account<=12 or daily:
                state["recent"]=list(regime.recent) if momentum else []
            if use_rsi:
                state["rsi"]={a:indicators[a] for a in targets}
            if use_peers:
                state["limits"] = {a:books[a].reserve for a in targets}
        seen = {(a,state["due"]):state["seen"] for a in state.get("targets",[])}
        if account in daily_calendar.ACCOUNTS:
            daily_calendar.observe(db,account,now,state,ready)
    due = [a for a in ASSETS if (a,boundary) in seen and state["start"]<=seen[a,boundary]<boundary
           and boundary>state["decision"] and now-boundary<=120_000]
    state["decision"] = boundary
    hits = set()
    for a,pos in state["positions"].items():
        # A quarter containing the buy is ambiguous. Use only confirmed post-entry seconds
        # from that quarter, and only sell on a new observed bid.
        check=(entry_checks or {}).get((account,a,pos["entry"]))
        if check and entry_stops.record(db,account,a,now,pos,check):
            hits.add(a)
        low = db.execute("SELECT min(l) FROM quotes WHERE asset=? AND t>?",
                         (a,pos["entry"])).fetchone()[0]
        if ((low is not None and low <= pos["stop"]) or
            (boundary > pos["entry"] and books[a].low <= pos["stop"])):
            hits.add(a)
    trend=switching and state.get("trend",False)
    # Scheduled entries include the signal quarter, but never the waiting quarter,
    # in the 96-quarter reserve. Shock entries freeze it before the shock itself.
    evening=daily and state.get("evening",False)
    limits={a:books[a].reserve for a in due} if trend or evening else state.get("limits")
    # Do not fund the next purchase with proceeds from the same book snapshot.
    conflict=priority and due and state["positions"]
    blocked=list(due) if conflict else []
    skipped=[]
    if account==weekly_policy.DYNAMIC:
        book_dynamics.remember(state,books,now)
        if due and evening and not blocked:
            asset,=due
            result=book_dynamics.gate(db,state,asset,books[asset],now)
            if result!="pass":
                skipped.append([asset,"SKIP",0,0,0,book_dynamics.REASONS[result]])
                due=[]
    audit=[] if account>=11 and use_rsi else None
    events = settle(state,books,[] if blocked else due,now,hits,staged=account==3 or use_peers,limits=limits,trend=trend,
                    rsi_values=state.get("rsi") if use_rsi else None,
                    stop_days=state.setdefault("stop_days",{}) if 8<=account<=12 or daily else None,
                    recent=state.get("recent",()) if 9<=account<=12 or daily else (),
                    early=10<=account<=12 or daily,retry=account==12 or (account==15 and not evening),
                    evening=evening,small_evening=account in (16,17,*weekly_policy.CADENCE),audit=audit,
                    quick_profit=account==17,midnight=evening and account in weekly_policy.MIDNIGHT_ACCOUNTS,
                    extension=evening and state.get("extension",False))
    entry_budget.store(db,account,now,audit)
    if account==weekly_policy.DYNAMIC:
        book_dynamics.review(db,state,books,now,sweep,(1-BUFFER)*(1-FEE))
        events.extend(skipped)
    events.extend([a,"SKIP",0,0,0,"Předchozí pozice ještě nebyla uzavřena"] for a in blocked)
    if account in daily_calendar.ACCOUNTS:
        daily_calendar.resolve(db,account,now,state,events,blocked)
    measure(state,books,events,now)
    db.execute("INSERT OR REPLACE INTO liquidity VALUES(?,?)",(account,json.dumps(state)))
    for event in events:
        s = books[event[0]]
        depth = json.dumps(dict(bids=s.bids,asks=s.asks,ts=s.time,seq=s.update_id))
        db.execute("INSERT INTO fills(t,asset,side,qty,value,pnl,reason,depth,account) "
                   "VALUES(?,?,?,?,?,?,?,?,?)",(now,*event,depth,account))
    return state


def account_report(db,folder,account,state):
    rows = [[utc(t),*r] for t,*r in db.execute(
        "SELECT t,asset,side,qty,value,pnl,reason FROM fills WHERE account=? ORDER BY rowid",
        (account,))]
    filename = {1:"depth-trades.csv",2:"flow-trades.csv",3:"staged-trades.csv",4:"reserve-trades.csv",
                5:"switch-trades.csv",6:"confirmed-trades.csv",7:"rsi-trades.csv",
                8:"cooldown-trades.csv",9:"focus-trades.csv",10:"early-trades.csv",
                11:"strength-trades.csv",12:"retry-trades.csv",13:"daily-trades.csv",
                **{i:slug+"-trades.csv" for i,(_,slug) in daily_policy.PRIORITY.items()}}[account]
    save_csv(folder/filename,"observed_utc asset side qty value_net fee_adjusted_pnl reason",rows)
    risk = state["risk"]
    pending = state.get("due",0)>state["decision"]
    return dict(start=utc(state["start"]),equity=risk["mark"],riskStart=utc(risk["start"]),
                drawdown=risk["drawdown"],worst=risk["worst"],missed=risk["missed"],
                cash=state["cash"],count=len(state["positions"]),events=rows[-10:][::-1],
                pending=state.get("targets",[]) if pending else [],
                due=utc(state["due"]) if pending else None)


def paper_gaps(db,account):
    """Report unobserved intervals. A later quote cannot backfill a missing book."""
    rows=db.execute("SELECT prev,t FROM (SELECT lag(t) OVER (ORDER BY t) prev,t "
                    "FROM paper_equity WHERE account=?) WHERE t-prev>180000 ORDER BY t",(account,))
    return [[utc(start),utc(end),round((end-start)/60000,1)] for start,end in rows]


def record(db, result, folder, regime=None,confirmed=None,ratios=None):
    _,bar,prices,_,observed,seen = result
    indicators={p[0]:p[4][-1][3] for p in (prices or []) if len(p)>4 and p[4]}
    boundary = bar.t
    db.execute("CREATE TABLE IF NOT EXISTS flow_signals(t INTEGER,asset TEXT,ratio REAL,due INTEGER,"
               "PRIMARY KEY(t,asset))")
    db.execute("CREATE TABLE IF NOT EXISTS peer_signals(t INTEGER,asset TEXT,hourly REAL,cap REAL,"
               "PRIMARY KEY(t,asset))")
    cache = {a:(ratio,due,hourly,cap) for a,ratio,due,hourly,cap in db.execute(
        "SELECT asset,ratio,due,hourly,cap FROM flow_signals JOIN peer_signals USING(t,asset) "
        "WHERE t=?",(boundary,))}
    db.execute("CREATE TABLE IF NOT EXISTS liquidity(id INTEGER PRIMARY KEY,state TEXT)")
    checks=entry_stops.collect(db,prices,boundary,observed)
    with ThreadPoolExecutor(max_workers=4) as pool:
        books = dict(zip(ASSETS,pool.map(lambda a: read(a,boundary,cache.get(a)),ASSETS)))
    now = market.current_time()
    if (now//STEP*STEP!=boundary or (observed is not None and observed>now)
            or any(abs(s.time-now)>15_000 for s in books.values())):
        raise ValueError("Snímky se časově rozcházejí.")
    db.execute("CREATE TABLE IF NOT EXISTS tape(asset TEXT,t INTEGER,seq INTEGER,bid REAL,ask REAL,"
               "spread_bp REAL,bid_depth REAL,ask_depth REAL,turnover REAL,buy_ratio REAL,trades INTEGER,"
               "capacity REAL,PRIMARY KEY(asset,t))")
    db.execute("CREATE TABLE IF NOT EXISTS paper_equity(account INTEGER,t INTEGER,cash REAL,"
               "equity REAL,peak REAL,drawdown REAL,max_drawdown REAL,PRIMARY KEY(account,t))")
    db.execute("CREATE INDEX IF NOT EXISTS tape_time ON tape(t)")
    db.execute("CREATE TABLE IF NOT EXISTS fills(t INTEGER,asset TEXT,side TEXT,qty REAL,value REAL,"
               "pnl REAL,reason TEXT,depth TEXT,account INTEGER DEFAULT 1)")
    if "account" not in {x[1] for x in db.execute("PRAGMA table_info(fills)")}:
        db.execute("ALTER TABLE fills ADD COLUMN account INTEGER DEFAULT 1")
    metrics = [s.metrics() for s in books.values()]
    with db:
        db.execute("BEGIN IMMEDIATE")
        entry_budget.prepare(db)
        states = {k:account_step(db,books,now,k,seen,regime,entry_checks=checks) for k in (1,2,3,4,5)}
        states[6]=account_step(db,books,now,6,seen,confirmed,entry_checks=checks)
        for k in (*range(7,14),*daily_policy.PRIORITY):
            states[k]=account_step(db,books,now,k,seen,regime,indicators,entry_checks=checks)
        db.executemany("INSERT INTO paper_equity VALUES(?,?,?,?,?,?,?)",
                       ((k,now,s["cash"],s["risk"]["mark"],s["risk"]["peak"],
                         s["risk"]["drawdown"],s["risk"]["worst"]) for k,s in states.items()))
        db.executemany("INSERT INTO tape VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",metrics)
        db.execute("DELETE FROM tape WHERE t<?",(now-30*DAY,))
        db.executemany("INSERT OR IGNORE INTO flow_signals VALUES(?,?,?,?)",
                       ((boundary,a,s.ratio,s.due) for a,s in books.items()))
        db.executemany("INSERT OR IGNORE INTO peer_signals VALUES(?,?,?,?)",
                       ((boundary,a,s.hourly,s.reserve) for a,s in books.items()))
        changed=depth_study.update(db,books,now)
    avg = statistics.mean(s.hourly for s in books.values())
    rows = [s.metrics()+[s.ratio,s.hourly-avg,s.reserve] for s in books.values()]
    save_csv(folder/"depth.csv","asset time_ms update_id bid ask spread_bp bid_usdt ask_usdt volume_usdt taker_buy_share trades capacity_usdt relative_volume relative_hourly reserve_usdt",rows)
    data = account_report(db,folder,1,states[1])
    data["entryBudget"]=entry_budget.report(db,folder)
    data["entryChecks"]=entry_stops.report(db,folder)
    data["dynamicChecks"]=book_dynamics.report(db,folder,states)
    data["calendar"]=daily_calendar.report(db,folder,now,states)
    data["weeks"]=daily_calendar.weekly_report(folder,data["calendar"],now)
    for k,days in weekly_policy.CADENCE.items():
        key=daily_policy.PRIORITY[k][0]
        last=weekly_policy.last_purchase(db,k)
        data[key+"Last"]=utc(last*DAY)[:10] if last is not None else None
        data[key+"Eligible"]=utc((last+days)*DAY)[:10] if last is not None else None
    data["study"]=depth_study.report(db,folder,now,changed)
    data["study"]["context"]=depth_context.report(db,folder,now,changed)
    paired=list(daily_policy.paired_exits(db))
    save_csv(folder/"quick-profit-pairs.csv","entry_utc asset paid_16 paid_17 sales_16 sales_17 "
             "quick_exit net_rate_16 net_rate_17 advantage_bp entry_ms",paired)
    data["pairedExits"]=paired[:10]
    daily=daily_policy.closed_days(db)
    save_csv(folder/"daily-results.csv","entry_day_utc kind pnl_usdt last_sale_utc",daily)
    data.update(closed=daily,daily=account_report(db,folder,13,states[13]),
                dailyUsed=states[13].get("signal_day")==now//DAY)
    for k,(key,slug) in daily_policy.PRIORITY.items():
        closed=daily_policy.closed_days(db,k,settled_before=utc(now)[:10])
        column="midnight_usdt" if k in weekly_policy.MIDNIGHT_ACCOUNTS else "evening_usdt"
        if k==weekly_policy.EXTENSION:
            column+=" extension_usdt"
        save_csv(folder/(slug+"-results.csv"),"entry_day_utc kind pnl_usdt last_sale_utc base_usdt "+column,closed)
        data[key]=account_report(db,folder,k,states[k])
        data[key+"Closed"]=closed
    gaps=paper_gaps(db,11)
    save_csv(folder/"strength-gaps.csv","previous_utc next_utc interval_minutes",gaps)
    data.update(gapCount=len(gaps),lastGap=gaps[-1] if gaps else None)
    data.update(metrics=rows,time=utc(now),observedMs=now,flow=account_report(db,folder,2,states[2]),
                staged=account_report(db,folder,3,states[3]),
                reserve=account_report(db,folder,4,states[4]),
                switcher=account_report(db,folder,5,states[5]),
                confirmed=account_report(db,folder,6,states[6]),
                rsi=account_report(db,folder,7,states[7]),
                cooldown=account_report(db,folder,8,states[8]),
                focus=account_report(db,folder,9,states[9]),
                early=account_report(db,folder,10,states[10]),
                strength=account_report(db,folder,11,states[11]),
                retry=account_report(db,folder,12,states[12]),
                strengthLeaders=list(regime.leaders) if regime is not None and regime.strong else [],
                qualified=vars(confirmed) if confirmed is not None else None,ratios=ratios or {},
                trend=vars(regime) if regime is not None else None)
    return data
