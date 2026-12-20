const test=require('node:test');
const assert=require('node:assert/strict');
const {Trades}=require('./ws_flow.cjs');
const {Book}=require('./ws_probe.cjs');
const {Refresh}=require('./ws_refresh.cjs');
const trade=(a,T,m=false)=>({a,T,m,p:'2',q:'3'});

test('support probe uses sells only, with their price and a three-second delay',()=>{
  const f=new Trades();
  for (const e of [trade(1,19000,true),trade(2,20000,true),trade(3,30000),
                   {...trade(4,57000,true),p:'5'},trade(5,57001,true)]) f.add(e,e.T);
  assert.deepEqual(f.sales(60000),[[20000000,6,2],[57000000,15,5]]);
  assert.equal(f.read(60000).sell,33);
  f.add(trade(8,58000,true),58000);
  assert.deepEqual(f.sales(60000),[]);
});

test('only observed taker orders within the past minute contribute',()=>{
  const f=new Trades();
  for (const e of [trade(1,1000),trade(2,2000),trade(3,50000,true),trade(4,60000),trade(4,60000),trade(5,62000)]) f.add(e,e.T);
  assert.deepEqual(f.read(61000),{buy:12,sell:6,count:3,last:60000,resets:0,ready:true});
  assert.equal(f.read(80000).ready,false);
});
test('sequence gaps invalidate the window, not the book',()=>{
  const f=new Trades();
  for (const e of [trade(1,1000),trade(3,61000),trade(4,61200),trade(5,61300)]) f.add(e,e.T);
  assert.equal(f.read(62000).ready,false);
  assert.equal(f.read(62000).resets,1);
  assert.throws(()=>f.add({...trade(6,61500),m:null},62000));
});
test('deeper reserve warns earlier and survives a swap',()=>{
  const snap={lastUpdateId:1,bids:Array.from({length:1000},(_,i)=>[2000-i,1]),
              asks:Array.from({length:1000},(_,i)=>[2001+i,1])};
  const active=new Book(snap,500);
  const standby=new Refresh(active,0);
  standby.load(snap);
  const next=standby.match(active);
  next.apply({U:2,u:2,b:snap.bids.slice(0,550).map(([v])=>[v,0]),a:[]});
  assert.equal(next.metrics().bid,1450);
  assert.equal(next.nearEdge,true);
});
