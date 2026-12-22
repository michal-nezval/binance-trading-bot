"""Time the public candle refresh, without writing any observation."""
import context160 as ctx
import observe160 as o
from observe160 import w,m,utc,STEP

if __name__=="__main__":
    m.check(not ctx.STOP.exists() and not ctx.PAUSE.exists(),"Paused")
    cache=ctx.read()
    model=o.LOAD(o.MODEL)["models"]["regime"]
    start=w.feed.server_time()
    at=(start-5000)//STEP*STEP
    m.check(0<at-cache[0]<=1000*w.MINUTE,"Need an older cache")
    panel=ctx.panel(at,cache)
    end=w.feed.server_time()
    for k in range(len(o.ASSETS)):
        ctx.predict(panel,k,model)
    print(utc(at),panel.shape,"elapsed ms",end-start,"latest",utc(end))
