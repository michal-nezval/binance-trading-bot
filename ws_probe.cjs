// Short, read-only Binance Spot order book check. Node.js 22+ with built-in WebSocket.
const allowed = new Set(['BTC','ETH','BNB','SOL','XRP','ADA','LINK','DOGE']);
const check = (ok, message) => { if (!ok) throw new Error(message); };

function update(side, rows) {
  for (const [price, amount] of rows) {
    const p = Number(price), q = Number(amount);
    check(Number.isFinite(p) && p > 0 && Number.isFinite(q) && q >= 0, 'Neplatná cenová úroveň.');
    if (q === 0) side.delete(p);
    else side.set(p, q);
  }
}

class Book {
  constructor(snapshot,warning=220) {
    this.warning=warning;
    this.id = snapshot.lastUpdateId;
    check(Number.isSafeInteger(this.id) && this.id > 0, 'Neplatné číslo snímku.');
    this.bids = new Map();
    this.asks = new Map();
    update(this.bids, snapshot.bids);
    update(this.asks, snapshot.asks);
    this.floor = Math.min(...this.bids.keys());
    this.ceiling = Math.max(...this.asks.keys());
    this.metrics();
  }
  apply(event) {
    check(Number.isSafeInteger(event.U) && Number.isSafeInteger(event.u) && event.U <= event.u,
          'Neplatné pořadí změn.');
    if (event.u <= this.id) return false;
    check(event.U <= this.id + 1, 'Mezera v pořadí změn. Knihu je nutné načíst znovu.');
    update(this.bids, event.b);
    update(this.asks, event.a);
    this.id = event.u;
    return true;
  }
  top() {
    const n=this.warning;
    const bids = [...this.bids.keys()].sort((a,b) => b-a).slice(0,n);
    const asks = [...this.asks.keys()].sort((a,b) => a-b).slice(0,n);
    this.nearEdge = bids.length<n || asks.length<n || bids[n-1]<this.floor || asks[n-1]>this.ceiling;
    bids.length=Math.min(100,bids.length);
    asks.length=Math.min(100,asks.length);
    check(bids.length === 100 && asks.length === 100 && bids[99] >= this.floor && asks[99] <= this.ceiling,
          'Počáteční snímek už nepokrývá 100 úrovní.');
    check(bids[0] < asks[0], 'Nekonzistentní nákupní a prodejní ceny.');
    return {bids,asks};
  }
  metrics(levels=0) {
    const {bids,asks}=this.top();
    const mid = (bids[0]+asks[0])/2;
    const sum = (prices, side) => prices.reduce((v,p) =>
      Math.abs(p/mid-1) <= 0.001 ? v + p*side.get(p) : v, 0);
    const result={bid:bids[0], ask:asks[0], buyers:sum(bids,this.bids), sellers:sum(asks,this.asks)};
    if (levels) {
      result.bids=bids.slice(0,levels).map(p=>[p,this.bids.get(p)]);
      result.asks=asks.slice(0,levels).map(p=>[p,this.asks.get(p)]);
    }
    return result;
  }
}

function probe(asset, seconds) {
  check(allowed.has(asset) && Number.isInteger(seconds) && seconds >= 1 && seconds <= 300,
        'Použití: node ws_probe.cjs SOL 15  (délka 1 až 300 sekund)');
  const symbol = asset+'USDT';
  const socket = new WebSocket('wss://data-stream.binance.vision/ws/'+symbol.toLowerCase()+'@depth@100ms');
  let book, first, last, timer, watchdog, count=0, done=false;
  const pending=[];
  function finish(error) {
    if (done) return;
    done=true;
    clearTimeout(watchdog);
    clearTimeout(timer);
    if (error) console.error(error.message || 'Připojení selhalo.');
    else console.log(symbol, '· navazujících aktualizací',count,'· poslední ID',book.id);
    socket.close();
    setTimeout(() => process.exit(error ? 1 : 0), 250);
  }
  watchdog=setTimeout(() => finish(new Error('Synchronizace se nezdařila v časovém limitu.')), 30000);
  function accept(event) {
    if (!book.apply(event)) return;
    const m=book.metrics();
    ++count;
    if (count === 1) {
      first=performance.now();
      timer=setTimeout(() => finish(),seconds*1000);
    }
    clearTimeout(watchdog);
    watchdog=setTimeout(() => finish(new Error('Proud změn se zastavil.')), 5000);
    const elapsed=Math.floor((performance.now()-first)/1000);
    if (elapsed !== last) {
      last=elapsed;
      console.log(symbol, new Date(event.E).toISOString(), 'bid',m.bid,'ask',m.ask,
                  '· hloubka nákup/prodej', Math.round(m.buyers),'/',Math.round(m.sellers),'USDT');
    }
  }
  async function synchronize() {
    for (let attempt=0;attempt<3;attempt++) {
      const response=await fetch('https://data-api.binance.vision/api/v3/depth?symbol='+symbol+'&limit=500',
                                 {signal:AbortSignal.timeout(9000)});
      check(response.ok, 'Nelze získat snímek, HTTP '+response.status);
      const data=await response.json();
      if (done) return;
      if (data.lastUpdateId < pending[0].U) continue;
      book=new Book(data);
      for (const event of pending) accept(event);
      pending.length=0;
      return;
    }
    throw new Error('Snímek je starší než první zpráva.');
  }
  socket.onmessage=({data}) => {
    if (done) return;
    try {
      const event=JSON.parse(data);
      check(event.e==='depthUpdate' && event.s===symbol, 'Neočekávaná zpráva.');
      if (book) accept(event);
      else if (pending.push(event) === 1) synchronize().catch(finish);
    } catch (error) { finish(error); }
  };
  socket.onerror=e => finish(new Error(e.message || 'WebSocket se nepodařilo připojit.'));
  socket.onclose=() => finish(new Error('Binance ukončila připojení.'));
}

if (require.main===module) {
  try { probe((process.argv[2] || 'BTC').toUpperCase(),Number(process.argv[3] || 15)); }
  catch (error) { console.error(error.message); process.exitCode=1; }
}
module.exports={Book};
