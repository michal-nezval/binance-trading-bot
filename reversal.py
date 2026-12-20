"""Long-only intraday flash reversal. A separate account, never routed to an exchange."""
from dataclasses import dataclass
from collections import deque
from math import isclose

from engine import CAPITAL, Costs
from market import STEP, Bar
from spot_archive import ASSETS, DAY

VERSION = "reversal-v2"
VOLUME_SHARE = .02  # 2% of average minute turnover during previous closed 15m


@dataclass(frozen=True)
class Plan:
    drop: float = .08
    four_hour: float = .10
    wick: bool = False
    wait: int = 1  # skip one whole candle after the trigger CLOSE
    hold: int = 16
    stop: float = .08
    per_asset: float = .20
    cap: float = .60
    costs: Costs = Costs()

    def __post_init__(self):
        if not (0 < self.drop < 1 and 0 < self.four_hour < 1 and 0 < self.stop < 1 and
                0 < self.per_asset <= self.cap <= 1 and self.wait >= 0 and self.hold >= 1):
            raise ValueError("Invalid reversal plan")


@dataclass(frozen=True)
class Position:
    asset: str
    signal: int
    entry: int
    basis: float
    buy: float
    qty: float
    stop: float
    deadline: int


@dataclass(frozen=True)
class RoundTrip:
    position: Position
    exit: int
    sell: float
    fees: float
    pnl: float
    reason: str


@dataclass(frozen=True)
class Snapshot:
    t: int
    cash: float
    equity: float
    low: float
    positions: tuple[Position, ...]
    pending: tuple[str, ...]
    due: int | None


class Portfolio:
    """A step processes one simultaneous bar per asset. Partial bars are never signals."""
    def __init__(self, plan=Plan(), capital=CAPITAL, assets=ASSETS):
        self.plan = plan
        self.assets = assets
        self.history = deque(maxlen=16)
        self.cash = capital
        self.positions = {}
        self.trades = []
        self.pending = ()
        self.due = None
        self.triggered = False
        self.last = None
        self.high = capital
        self.dd = 0.
        self.low_dd = 0.

    def allocation(self, asset, budget):
        return budget

    def _open(self, prices, t):
        p = self.plan
        fraction = min(p.per_asset, p.cap / len(self.pending))
        budget = self.cash * fraction
        for a in self.pending:
            allocation = self.allocation(a, budget)
            if allocation <= 0:
                continue
            price = prices[a].open
            buy = price * (1+p.costs.slip)
            qty = allocation / (price * p.costs.buy)
            deadline = min(t + p.hold*STEP, (t//DAY+1)*DAY - STEP)
            self.positions[a] = Position(a, t-(1+p.wait)*STEP, t, allocation,
                                         buy, qty, price*(1-p.stop), deadline)
            self.cash -= allocation
        self.pending, self.due = (), None

    def _close(self, a, t, price, reason):
        c = self.plan.costs
        pos = self.positions.pop(a)
        net = pos.qty * price * c.sell
        sell = price * (1-c.slip)
        self.cash += net
        self.trades.append(RoundTrip(pos, t, sell, (pos.buy+sell)*pos.qty*c.fee,
                                     net-pos.basis, reason))

    def _hits(self, prices):
        if self.plan.wick:
            return tuple(a for a in self.assets if prices[a].low <= prices[a].open*(1-self.plan.drop))
        return tuple(a for a in self.assets if
                     (len(self.history) >= 4 and
                      prices[a].close <= self.history[-4][a].close*(1-self.plan.drop)) or
                     (len(self.history) == 16 and
                      prices[a].close <= self.history[0][a].close*(1-self.plan.four_hour)))

    def step(self, prices: dict[str, Bar], *, closed=True, enabled=True):
        if set(prices) != set(self.assets):
            raise ValueError("Chybí část cen pro koš.")
        t = prices[self.assets[0]].t
        if any(bar.t != t for bar in prices.values()):
            raise ValueError("Nesynchronní svíčky.")
        if self.last is not None and t != self.last + STEP:
            raise ValueError("Nesouvislé svíčky.")
        if t % DAY == 0:
            if self.pending or self.positions:
                raise ValueError("Neuzavřený předchozí den.")
            self.triggered = False
        if self.due == t:
            self._open(prices, t)
        for a, pos in list(self.positions.items()):
            bar = prices[a]
            if bar.open <= pos.stop:
                self._close(a, t, bar.open, "Skok pod stop")
            elif t >= pos.deadline:
                self._close(a, t, bar.open, "Konec dne" if t%DAY == DAY-STEP else "Časový limit")
            elif bar.low <= pos.stop:
                self._close(a, t, pos.stop, "Stop-loss")
        # No pending orders across midnight. Only the first simultaneous shock per day.
        due = t + (1+self.plan.wait)*STEP
        if enabled and closed and not self.triggered and due < (t//DAY+1)*DAY - 4*STEP:
            hit = self._hits(prices)
            if hit:
                self.triggered = True
                self.pending, self.due = hit, due
        if closed:
            self.history.append(prices)
        c = self.plan.costs
        mark = self.cash + sum(p.qty * prices[a].close * c.sell for a,p in self.positions.items())
        low = self.cash + sum(p.qty * prices[a].low * c.sell for a,p in self.positions.items())
        self.low_dd = max(self.low_dd, 1-low/self.high)
        self.high = max(self.high, mark)
        self.dd = max(self.dd, 1-mark/self.high)
        self.last = t
        return Snapshot(t, self.cash, mark, low, tuple(self.positions.values()), self.pending, self.due)

    def skip_halt(self, t):
        if self.last != t-STEP or t%DAY or self.positions or self.pending:
            raise ValueError("Cannot skip a partial or exposed day")
        self.last += DAY
        self.history.clear()

    def reconcile(self, capital=CAPITAL):
        if self.positions or self.pending or not isclose(
                self.cash, capital+sum(x.pnl for x in self.trades), abs_tol=1e-6):
            raise ValueError("Účet nesouhlasí s deníkem.")
