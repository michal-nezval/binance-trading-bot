const test=require('node:test');
const assert=require('node:assert/strict');
const {Book}=require('./ws_probe.cjs');
const {Refresh}=require('./ws_refresh.cjs');

function snapshot(lastUpdateId=100,n=500) {
  return {lastUpdateId,bids:Array.from({length:n},(_,i)=>[10000-i,10]),
          asks:Array.from({length:n},(_,i)=>[10001+i,12])};
}

test('warning at 219 known levels even if deeper unknown levels were updated',()=>{
  const active=new Book(snapshot(100,220));
  assert.equal(active.nearEdge,false);
  active.apply({U:101,u:101,b:[[10000,0],[9000,5]],a:[]});
  assert.equal(active.metrics().bid,9999);
  assert.equal(active.nearEdge,true);
});

test('book at edge can be replaced while overlapping updates are buffered',()=>{
  const active=new Book(snapshot(100,160));
  const fresh=new Refresh(active,0);
  const event={U:101,u:103,b:[[10000,0],[9999,25]],a:[[10001,42]]};
  active.apply(event);
  fresh.advance(event);
  assert.equal(fresh.match(active),null);
  fresh.load(snapshot(101));
  const next=fresh.match(active);
  assert.deepEqual(next.metrics(100),active.metrics(100));
  assert.equal(next.nearEdge,false);
  assert.equal(next.id,103);
  assert.equal(next.apply(event),false);
  const move={U:104,u:104,b:Array.from({length:80},(_,i)=>[9999-i,0]),a:[]};
  active.apply(move);
  next.apply(move);
  assert.throws(()=>active.metrics(),/100/);
  assert.equal(next.metrics().bid,9919);
});

test('snapshot ahead waits for independent confirmation, including a partial overlap',()=>{
  const active=new Book(snapshot());
  const fresh=new Refresh(active,0);
  const raw=snapshot(103);
  raw.bids[0][1]=76;
  fresh.load(raw);
  assert.equal(fresh.match(active),null);
  assert.equal(active.bids.get(10000),10);
  for (const e of [{U:101,u:102,b:[],a:[]},{U:103,u:105,b:[[10000,76]],a:[]}]) {
    active.apply(e);
    fresh.advance(e);
    assert.equal(fresh.match(active)?.id,e.u===105?105:undefined);
  }
});

test('mismatch on level 100 blocks a swap even when the best prices agree',()=>{
  for (const side of ['bids','asks']) {
    const active=new Book(snapshot());
    const fresh=new Refresh(active,0);
    const raw=snapshot();
    raw[side][99][1]=1;
    fresh.load(raw);
    assert.throws(()=>fresh.match(active),/Neshoda/);
  }
});

test('stale or invalid backup is isolated, real sequence gaps still invalidate active book',()=>{
  const active=new Book(snapshot());
  const fresh=new Refresh(active,0);
  assert.throws(()=>fresh.load(snapshot(99)),/Stale/);
  assert.throws(()=>fresh.load(snapshot(100,99)),/100/);
  assert.equal(active.id,100);
  assert.throws(()=>active.apply({U:102,u:103,b:[],a:[]}),/Mezera/);
  assert.equal(active.id,100);
});

test('standby buffer is bounded',()=>{
  const active=new Book(snapshot());
  const fresh=new Refresh(active,0);
  for (let i=0;i<500;i++) fresh.advance({U:101+i,u:101+i,b:[],a:[]});
  assert.throws(()=>fresh.advance({U:601,u:601,b:[],a:[]}),/overflow/);
});
