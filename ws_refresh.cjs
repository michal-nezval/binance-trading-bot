// A standby snapshot can be ahead of the active stream. Never emit it before
// the active stream independently reaches its update ID and agrees on depth.
const {Book}=require('./ws_probe.cjs');

class Refresh {
  constructor(active,started) {
    this.anchor=active.id;
    this.warning=active.warning;
    this.started=started;
    this.pending=[];
    this.candidate=null;
  }
  load(snapshot) {
    if (this.candidate || snapshot.lastUpdateId<this.anchor) throw new Error('Stale standby snapshot');
    const book=new Book(snapshot,this.warning);
    for (const event of this.pending) book.apply(event);
    this.candidate=book;
    this.pending=null;
  }
  advance(event) {
    if (this.candidate) this.candidate.apply(event);
    else if (this.pending.push(event)>500) throw new Error('Standby buffer overflow');
  }
  match(active) {
    const fresh=this.candidate;
    if (!fresh || fresh.id>active.id) return null;
    if (fresh.id!==active.id) throw new Error('Standby sequence mismatch');
    const a=active.top(),b=fresh.top();
    for (const side of ['bids','asks']) {
      for (let i=0;i<100;i++) {
        const price=a[side][i];
        if (price!==b[side][i] || active[side].get(price)!==fresh[side].get(price))
          throw new Error('Neshoda knih na stejném ID změny.');
      }
    }
    return fresh;
  }
}

module.exports={Refresh};
