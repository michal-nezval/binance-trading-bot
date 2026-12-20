// Aggregate only trades already received at the book event. A gap in trade
// IDs invalidates the rolling window, but must never block a protective sell.
class Trades {
  constructor() {
    this.rows=[];
    this.last=0;
    this.resets=0;
  }
  add(e,now) {
    const value=Number(e.p)*Number(e.q);
    if (!Number.isSafeInteger(e.a) || e.a<=0 || !Number.isSafeInteger(e.T) ||
        typeof e.m!=='boolean' || !(Number(e.p)>0 && value>0 && Number.isFinite(value)) ||
        e.T>now+1000 || e.T<=0) throw new Error('Invalid trade');
    if (e.a<=this.last) return;
    if (this.last && (e.a!==this.last+1 || e.T<this.time)) {
      this.rows=[];
      this.resets++;
    }
    if (!this.rows.length) this.start=e.T;
    this.last=e.a;
    this.time=e.T;
    this.rows.push([e.T,value,!e.m,Number(e.p)]);
    if (this.rows.length>100000) {
      this.rows=[];
      this.resets++;
    }
  }
  sales(t) {
    // Closed interval, milliseconds. Never use a trade from the newest three seconds.
    return this.rows.filter(([at,,buy])=>!buy && at>=t-40000 && at<=t-3000)
      .map(([at,value,,price])=>[at*1000,value,price]);
  }
  read(t) {
    let buy=0,sell=0,count=0,last=0;
    let i=0;
    while (i<this.rows.length && this.rows[i][0]<=t-60000) i++;
    if (i) this.rows.splice(0,i);
    for (const [at,value,takerBuy] of this.rows) {
      if (at>t) break;
      if (takerBuy) buy+=value;
      else sell+=value;
      last=at;
      count++;
    }
    return {buy,sell,count,last,resets:this.resets,
            ready:count>=3 && t-last<=15000 && t-this.start>=60000};
  }
}
module.exports={Trades};
