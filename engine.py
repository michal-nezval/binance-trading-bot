"""Intraday simulator. The signal at index i only sees completed candles before i."""
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone

from market import STEP, stamp

CAPITAL = 10_000.0
RISK = .0025
CAP = .20
DAY = 96 * STEP
MAX_TRADES = 3
COOLDOWN = 4 * STEP
WARMUP = 96
TRAIN = 60 * 96
VERSION = "waves-15m-v1"


@dataclass(frozen=True)
class Rules:
    window: int
    drop: float
    atr_drop: float
    target: float
    duration: int
    trend: bool = False


MODELS = {
    "Korekce": Rules(12, .012, 2.0, .009, 8, True),
    "Odraz": Rules(8, .015, 3.0, .012, 12),
    "Výprodej": Rules(16, .025, 4.0, .018, 16),
}
FAST = "Vlnky"
RULES = {**MODELS, FAST: Rules(8, .005, 1.5, .006, 4)}


@dataclass(frozen=True)
class Costs:
    fee: float = .001
    slip: float = .0005

    @property
    def buy(self):
        return (1 + self.slip) * (1 + self.fee)

    @property
    def sell(self):
        return (1 - self.slip) * (1 - self.fee)


def month(t):
    return stamp(datetime.fromtimestamp(t / 1000, timezone.utc).strftime("%Y-%m-01"))


def required_start(t):
    return month(t) - (TRAIN + WARMUP) * STEP


@dataclass(frozen=True)
class Signal:
    peak: float
    trough: float
    last: float
    atr: float
    threshold: float
    rebound: bool
    trend_ok: bool

    @property
    def drop(self):
        return 1 - self.trough / self.peak

    @property
    def enter(self):
        return (self.trend_ok and self.rebound and self.drop >= self.threshold
                and self.last < (self.peak + self.trough) / 2)


def signal(bars, i, model):
    if i < WARMUP:
        raise ValueError("Chybí historie pro indikátory.")
    rules = RULES[model]
    last, prev = bars[i-1], bars[i-2]
    # The peak must predate the trough. Require a green close above the previous high.
    peak = max(x.high for x in bars[i-rules.window:i-3])
    trough = min(x.low for x in bars[i-3:i])
    atr = sum(max(bars[j].high, bars[j-1].close) - min(bars[j].low, bars[j-1].close)
              for j in range(i - 14, i)) / 14
    threshold = max(rules.drop, rules.atr_drop * atr / peak)
    trend_ok = not rules.trend or last.close > bars[i-WARMUP].open
    # Avoid chasing a bounce if reaching the target would require a new high.
    room = model == FAST or peak - last.close >= max(rules.target * last.close, 3 * atr)
    rebound = last.close > max(last.open, prev.high) and (model == FAST or last.low > trough)
    return Signal(peak, trough, last.close, atr, threshold, rebound, trend_ok and room)


@dataclass
class Trade:
    t: int
    side: str
    price: float
    qty: float
    fee: float
    pnl: float | None
    reason: str
    model: str


@dataclass
class Account:
    costs: Costs
    cash: float = CAPITAL
    qty: float = 0.
    basis: float = 0.
    stop: float = 0.
    target: float = 0.
    deadline: int = 0
    resume: int = 0
    day: int = -1
    entries: int = 0
    model: str = ""
    trades: list[Trade] = field(default_factory=list)

    def value(self, price):
        return self.cash + self.qty * price * self.costs.sell

    def buy(self, t, price, atr, model):
        c, rules = self.costs, RULES[model]
        stop = price - max(.0065 * price, 2 * atr)
        unit = price * c.buy
        size = min(CAP * self.cash / unit, RISK * self.cash / (unit - stop * c.sell))
        if stop <= 0 or size * unit < 10:
            return
        self.qty, self.basis, self.stop, self.model = size, size * unit, stop, model
        self.cash -= self.basis
        self.target = price + max(price * rules.target, 3 * atr)
        self.deadline = min(t + rules.duration * STEP, (t // DAY + 1) * DAY - STEP)
        self.entries += 1
        fill = price * (1 + c.slip)
        self.trades.append(Trade(t, "BUY", fill, size, size * fill * c.fee, None,
                                 "Odraz po poklesu", model))

    def sell(self, t, price, reason):
        fill = price * (1 - self.costs.slip)
        net = price * self.qty * self.costs.sell
        self.cash += net
        self.trades.append(Trade(t, "SELL", fill, self.qty, self.qty * fill * self.costs.fee,
                                 net - self.basis, reason, self.model))
        self.qty = self.basis = self.stop = self.target = 0.
        self.model = ""
        self.resume = t + COOLDOWN

    def process(self, bar, s, model):
        if self.day != bar.t // DAY:
            self.day = bar.t // DAY
            self.entries = 0
        if self.qty:
            if bar.open <= self.stop:
                self.sell(bar.t, bar.open, "Skok pod stop")
            elif bar.t % DAY == DAY - STEP:
                self.sell(bar.t, bar.open, "Konec dne")
            elif s.last >= self.target:
                self.sell(bar.t, bar.open, "Dosažení cíle")
            elif bar.t >= self.deadline:
                self.sell(bar.t, bar.open, "Časový limit")
        elif (bar.t >= self.resume and self.entries < MAX_TRADES
              and bar.t % DAY < DAY - 4 * STEP and s.enter):
            self.buy(bar.t, bar.open, s.atr, model)
        # Protective stop only. The profit target requires a completed close, so
        # a candle touching both levels cannot produce an optimistic exit.
        if self.qty and bar.low <= self.stop:
            self.sell(bar.t, self.stop, "Stop-loss")


@dataclass
class Point:
    t: int
    price: float
    equity: float
    hold: float
    drawdown: float


@dataclass
class Result:
    account: Account
    points: list[Point] = field(default_factory=list)
    selections: dict = field(default_factory=dict)

    @property
    def gain(self):
        return self.points[-1].equity / CAPITAL - 1

    @property
    def drawdown(self):
        return max(p.drawdown for p in self.points)

    @property
    def closed(self):
        return [x for x in self.account.trades if x.pnl is not None]


def fit(bars, end, costs, signals=None):
    """Use only the 60 days preceding the first execution of a new month."""
    if end < TRAIN + WARMUP:
        raise ValueError("Chybí data pro trénink.")
    scores = {}
    for model in MODELS:
        account = Account(costs)
        peak = CAPITAL
        dd = 0
        for i in range(end - TRAIN, end):
            s = signals[model][i] if signals else signal(bars, i, model)
            account.process(bars[i], s, model)
            value = account.value(bars[i].close)
            peak = max(peak, value)
            dd = max(dd, 1 - value / peak)
        scores[model] = math.log(value / CAPITAL) - dd
    return max(scores, key=scores.get), scores


def simulate(bars, start, costs=Costs(), fixed=None, signals=None):
    if not bars or bars[0].t > required_start(start) or bars[-1].t < start:
        raise ValueError("Nedostatek dat pro simulaci.")
    if any(b.t - a.t != STEP for a, b in zip(bars, bars[1:])) or start % STEP:
        raise ValueError("Data nejsou souvislá nebo začátek neleží na hranici svíčky.")
    account = Account(costs)
    result = Result(account)
    first = (start - bars[0].t) // STEP
    hold_qty = CAPITAL / (bars[first].open * costs.buy)
    peak = CAPITAL
    period = None
    for i in range(first, len(bars)):
        bar = bars[i]
        if period is None or bar.t % DAY == 0:
            period = month(bar.t)
        if period not in result.selections:
            result.selections[period] = ((fixed, {}) if fixed else
                                         fit(bars, (period-bars[0].t)//STEP, costs, signals))
        model = result.selections[period][0]
        s = signals[model][i] if signals else signal(bars, i, model)
        account.process(bar, s, model)
        equity = account.value(bar.close)
        peak = max(peak, equity)
        result.points.append(Point(bar.t, bar.close, equity, hold_qty * bar.close * costs.sell,
                                   1 - equity / peak))
    return result
