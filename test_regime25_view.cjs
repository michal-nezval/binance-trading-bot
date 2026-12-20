const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const page=fs.readFileSync(path.join(__dirname,'basket.html'),'utf8');
const source=page.slice(page.indexOf('function hourStatus('),page.indexOf('function showHour('));
const hourStatus=new Function('n',source+';return hourStatus;')(x=>String(x));
const t=9000000+60000;
const prices=['BTC','ETH','BNB','SOL','XRP','ADA','LINK','DOGE'].map(a=>[a,0,-.004]);

test('hourly status requires eight current finalized public observations',()=>{
 assert.equal(hourStatus(prices,t,t)[2],'down');
 assert.equal(hourStatus(prices,t-1,t)[0],'Čekám na potvrzení');
 assert.equal(hourStatus(prices,t,t+150001)[0],'Neaktuální data');
 assert.equal(hourStatus(prices.slice(0,7),t,t)[0],'Chybí data');
});
test('direction is confirmed by BTC plus at least five other pairs',()=>{
 const m=prices.map(r=>[r[0],0,.004]);
 m[6][2]=m[7][2]=0;
 assert.equal(hourStatus(m,t,t)[2],'up');
 m[5][2]=0;
 assert.equal(hourStatus(m,t,t)[0],'Pohyb do strany');
});
