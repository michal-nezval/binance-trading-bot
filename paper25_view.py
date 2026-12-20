"""Local, self-contained view of the paired experiment."""
from exit25 import MIN_GROUPS,MARGIN
from learner24 import dump
from report import atomic,save_csv
from ws_paper import ASSETS,BASE,DAY,export,valuation


def publish(service,now,folder):
    folder.mkdir(exist_ok=True,parents=True)
    main=service.main
    db=service.db
    markets=[]
    context=main.market(now)
    for asset in ASSETS:
        r=main.latest.get(asset)
        if not r or not 0<=now-r['t']<=5000:
            markets.append([asset,None,None,None,None,None,None])
            continue
        f=r['flow']
        depth=r['buyers']+r['sellers']
        markets.append([asset,r['bid'],context['moves'].get(asset),f['count'],
                        f['buy']/(f['buy']+f['sell']) if f['ready'] else None,
                        r['buyers']/depth if depth else None, bool(main.metrics.get(asset))])
    cutoff=(now//DAY-59)*DAY
    hours,n=db.execute("""SELECT count(DISTINCT closed/3600000),count(*) FROM exits
                        WHERE status='done' AND closed>=?""",(cutoff,)).fetchone()
    counts=dict(db.execute("SELECT status,count(*) FROM exits GROUP BY status"))
    pairs=db.execute("""SELECT t,asset,kind,status,early,standard,prediction FROM exits
                        ORDER BY id DESC LIMIT 32""").fetchall()
    scored=db.execute("""SELECT count(*),sum(early>standard),sum(early-standard) FROM exits
                       WHERE status='done' AND prediction>? AND kind='entry'""",(MARGIN,)).fetchone()
    accounts=[]
    for trial,name,file in [(main,'25 · Oba filtry','trades'),(service.control,'Kontrola','control'),
                            (service.flow,'Jen tok obchodů','flow'),(service.breadth,'Jen směr trhu','breadth')]:
        export(trial,folder/(file+'.csv'))
        accounts.append([name,valuation(trial,now),trial.state])
    journal=db.execute("""SELECT * FROM (
            SELECT t,'25',asset,action,reason,pnl FROM journal WHERE action!='GAP'
            UNION ALL SELECT t,'Kontrola',asset,action,reason,pnl FROM control_journal WHERE action!='GAP'
            UNION ALL SELECT t,'Tok',asset,action,reason,pnl FROM flow_journal WHERE action!='GAP'
            UNION ALL SELECT t,'Trh',asset,action,reason,pnl FROM breadth_journal WHERE action!='GAP'
            ) ORDER BY t DESC LIMIT 20""").fetchall()
    data=dict(now=now,markets=markets,context=context,accounts=accounts,journal=journal,
              gaps=main.gaps,updates=main.updates,counts=counts,hours=hours,n=n,required=MIN_GROUPS,
              version=main.study.day if main.study.weights else None,pairs=pairs,scored=scored)
    template=(BASE/'paper25_view.html').read_text(encoding='utf-8')
    atomic(folder/'paper.html',template.replace('__DATA__',dump(data).replace('<',r'\u003c')))
    signature=(counts,db.execute('SELECT count(checkpoint) FROM exits WHERE status="tracking"').fetchone()[0])
    if getattr(main,'last_export',None)!=signature or not (folder/'exits.csv').exists():
        save_csv(folder/'exits.csv','decision_ms asset kind state checkpoint_ms model_ms prediction early standard cost closed_ms',
                 db.execute("""SELECT t,asset,kind,status,checkpoint,model,prediction,early,standard,cost,closed
                               FROM exits ORDER BY id DESC LIMIT 2000"""))
        main.last_export=signature
    return accounts[0][1]
