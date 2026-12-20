"""Cadence of optional intraday orders. All day numbers and weeks are UTC."""
from spot_archive import DAY

MIDNIGHT=20
EXTENSION=21
DYNAMIC=22
EXTENSION_LABEL="Doplňkový růst"
EXTENSION_TAKE=.024
MIDNIGHT_ACCOUNTS=(MIDNIGHT,EXTENSION,DYNAMIC)
CADENCE={18:7,19:6,MIDNIGHT:6,EXTENSION:6,DYNAMIC:6}


def last_purchase(db,account=18):
    sql="SELECT max(t) FROM fills WHERE account=? AND side='BUY' AND qty>0"
    args=(account,)
    if account==EXTENSION:
        # Extra trend purchases leave the six-day schedule unchanged.
        sql+=" AND COALESCE(reason,'') NOT LIKE ?"
        args+=(EXTENSION_LABEL+"%",)
    row=db.execute(sql,args).fetchone()
    return None if row[0] is None else row[0]//DAY


def next_day(db,account):
    last=last_purchase(db,account)
    return None if last is None else last+CADENCE[account]


def eligible(db,account,day):
    if account not in CADENCE:
        return True
    ready=next_day(db,account)
    return ready is None or day>=ready


def weekday(day):
    return (day+3)%7


def due(day,last,rule):
    if last is not None and last>day:
        raise ValueError("Fill date in the future")
    if rule=="rolling":
        return last is None or day-last>=CADENCE[18]
    if rule=="sunday":
        return weekday(day)==6 and (last is None or day-last>=7)
    raise ValueError("Unknown weekly rule")


def allowed(rule):
    def accept(t,kind,last_slot):
        day=t//DAY
        if last_slot is not None and last_slot>t:
            raise ValueError("Fill slot in the future")
        last=None if last_slot is None else last_slot//DAY
        if rule=="clock":
            # Defer only if tomorrow's same evening slot is still within 168 hours.
            return last_slot is None or t+DAY>last_slot+7*DAY
        if rule=="reserve":
            return last is None or day-last>=CADENCE[19]
        if rule=="selective":
            return False
        if rule=="daily":
            return True
        if rule in ("sunday","rolling"):
            return due(day,last,rule)
        if rule in ("up","first","up_only","first_only"):
            if last is not None and last>=day-weekday(day):
                return False
            return kind=="impulse" or (weekday(day)==6 and not rule.endswith("_only"))
        raise ValueError("Unknown weekly rule")
    return accept
