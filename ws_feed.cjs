// Public Spot data only. One combined connection, independently resynchronised books.
const {Book}=require('./ws_probe.cjs');
const {Refresh}=require('./ws_refresh.cjs');
const {Trades}=require('./ws_flow.cjs');
const supportProbe=process.argv.includes('--support-probe');
const flow=process.argv.includes('--flow') || supportProbe;
const deep=s=>flow && ['BTC','ETH'].includes(s.asset);
const assets=['BTC','ETH','BNB','SOL','XRP','ADA','LINK','DOGE'];
const streams=assets.flatMap(a=>['depth@100ms',...(flow?['aggTrade']:[])].map(
  suffix=>a.toLowerCase()+'usdt@'+suffix)).join('/');
const endpoint='wss://data-stream.binance.vision/stream?streams='+streams;
const write=x=>process.stdout.write(JSON.stringify(x)+'\n');

function run(probe=false,exercise=false) {
  let socket, states, reconnect, wait=1000, lastMessage=0, rateLimit=0, blocked=false;
  const counts={},refreshes={},failures={},trades={},seen={};
  let gaps=0;
  function reset(s,reason,delay=5000) {
    if (states.get(s.asset)!==s) return;
    gaps++;
    states.set(s.asset,{asset:s.asset,after:Date.now()+delay,errors:(s.errors||0)+1});
    write({type:'gap',asset:s.asset,reason});
  }
  function apply(s,event,buffered=false) {
    if (!s.book.apply(event)) return;
    const now=Date.now();
    if (s.refresh) {
      try {
        if (now-s.refresh.started>15000) throw new Error('Standby timeout');
        s.refresh.advance(event);
      } catch {
        discard(s,now);
      }
      if (s.refresh) promote(s);
    }
    s.changes++;
    // Never trade on a buffered packet or extrapolate a book across a gap.
    if (buffered || now-event.E>3000 || event.E-now>1000 ||
        Math.floor(event.E/1000)<=Math.floor(s.last/1000) || blocked) return;
    const m=s.book.metrics(supportProbe?20:5);
    if (!s.refresh && now>=Math.max(rateLimit,s.nextRefresh||0) &&
        (s.book.nearEdge || s.book.bids.size+s.book.asks.size>6000 ||
         (exercise && !refreshes[s.asset] && counts[s.asset]>=3))) {
      refresh(s,now);
    }
    s.last=event.E;
    counts[s.asset]=(counts[s.asset]||0)+1;
    const item={type:'book',asset:s.asset,t:event.E,received:now,id:s.book.id,changes:s.changes,
                refreshes:refreshes[s.asset]||0,refreshFailures:failures[s.asset]||0,...m};
    if (flow) {
      item.flow=trades[s.asset].read(event.E);
      if (supportProbe) item.sales=trades[s.asset].sales(event.E);
      if (item.flow.count) seen[s.asset]=item.flow.count;
    }
    s.changes=0;
    if ((!probe || supportProbe) && !write(item)) {
      blocked=true;
      process.stdout.once('drain',()=>{blocked=false;});
    }
  }
  async function snapshot(s) {
      const url='https://data-api.binance.vision/api/v3/depth?symbol='+s.asset+'USDT&limit='+(deep(s)?1000:500);
      const response=await fetch(url,{signal:AbortSignal.timeout(12000)});
      if (response.status===429 || response.status===418) {
        const delay=Number(response.headers.get('retry-after'))||300;
        rateLimit=Math.max(rateLimit,Date.now()+Math.max(60,delay)*1000);
      }
      if (!response.ok) throw new Error('HTTP '+response.status);
      return await response.json();
  }
  function discard(s,now) {
    s.refresh=null;
    s.nextRefresh=now+30000;
    failures[s.asset]=(failures[s.asset]||0)+1;
  }
  function promote(s) {
    const candidate=s.refresh.match(s.book);
    if (!candidate) return;
    s.book=candidate;
    s.refresh=null;
    refreshes[s.asset]=(refreshes[s.asset]||0)+1;
  }
  async function refresh(s,now) {
    const standby=s.refresh=new Refresh(s.book,now);
    s.nextRefresh=now+(deep(s)?15000:60000);
    try {
      const raw=await snapshot(s);
      if (states.get(s.asset)!==s || s.refresh!==standby) return;
      standby.load(raw);
    } catch {
      if (states.get(s.asset)===s && s.refresh===standby) discard(s,Date.now());
      return;
    }
    // Disagreement at the same sequence number invalidates continuity.
    try { promote(s); } catch (e) { reset(s,e.message); }
  }
  async function sync(s) {
    try {
      const raw=await snapshot(s);
      if (states.get(s.asset)!==s) return;
      if (raw.lastUpdateId<s.pending[0].U) throw new Error('Outdated snapshot');
      s.book=new Book(raw,deep(s)?500:220);
      s.changes=0;
      s.last=0;
      for (const event of s.pending) apply(s,event,true);
      s.pending=null;
      s.ready=Date.now();
      s.errors=0;
    } catch (e) {
      reset(s,e.message,Math.min(120000,5000*2**Math.min(5,s.errors||0)));
    }
  }
  function drop(ws,reason) {
    if (socket!==ws) return;
    socket=null;
    states.clear();
    gaps++;
    write({type:'gap',reason});
    ws.close();
    reconnect=setTimeout(connect,wait);
    wait=Math.min(wait*2,60000);
  }
  function connect() {
    const ws=socket=new WebSocket(endpoint);
    states=new Map(assets.map(asset=>[asset,{asset,after:0}]));
    if (flow) for (const asset of assets) trades[asset]=new Trades();
    lastMessage=Date.now();
    ws.onmessage=({data})=>{
      if (socket!==ws) return;
      let s;
      try {
        const {stream,data:e}=JSON.parse(data);
        s=states.get(e.s.slice(0,-4));
        if (flow && s && e.e==='aggTrade' && e.s===s.asset+'USDT' && stream===e.s.toLowerCase()+'@aggTrade') {
          try { trades[s.asset].add(e,Date.now()); }
          catch { trades[s.asset]=new Trades(); }
          return;
        }
        if (!s || e.e!=='depthUpdate' || e.s!==s.asset+'USDT' || stream!==e.s.toLowerCase()+'@depth@100ms'
            || !Number.isSafeInteger(e.E)) throw new Error('Invalid public stream');
        lastMessage=Date.now();
        wait=1000;
        if (s.book) return apply(s,e);
        if (lastMessage<Math.max(rateLimit,s.after)) return;
        if (!s.pending) {
          s.pending=[e];
          sync(s);
        } else if (s.pending.push(e)>500) reset(s,'Buffer overflow');
      } catch (e) {
        if (s) reset(s,e.message);
        else drop(ws,e.message);
      }
    };
    ws.onerror=()=>drop(ws,'Connection error');
    ws.onclose=()=>drop(ws,'Connection closed');
  }
  connect();
  setInterval(()=>{
    if (!socket) return;
    const now=Date.now();
    if (now-lastMessage>20000) return drop(socket,'No WebSocket traffic');
    for (const s of states.values()) {
      if (s.book && now-(s.last||s.ready)>15000) reset(s,'No fresh updates');
    }
  },2000);
  if (probe) setTimeout(()=>{
    write({counts,refreshes,failures,gaps,seen});
    const ok=assets.every(a=>counts[a]>0 && (!exercise || refreshes[a]>0) && (!flow || seen[a]>0));
    process.exit(ok && (!exercise || !gaps)?0:1);
  },supportProbe?95000:25000);
  else {
    process.stdin.resume();
    process.stdin.on('end',()=>process.exit(0));
    process.stdout.on('error',()=>process.exit(1));
  }
}
if (require.main===module) {
  const exercise=process.argv.includes('--probe-refresh');
  run(exercise || supportProbe || process.argv.includes('--probe'),exercise);
}
