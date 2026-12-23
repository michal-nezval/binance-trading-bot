"""Oprava chyby v datech, pravidlo zapsane PRED vypoctem vynosu, jedina verze:
poplatky mince s vlastni siti = poplatky aplikaci na siti (dosavadni rada) + transakcni poplatky site (DefiLlama summary/fees/<sit>, protocolType chain), secte se, co ten den existuje.
Mince, ktera mela jen radu vlastniho protokolu (RUNE, DYDX, TIA, AXL), zustava. Mince bez dosavadni rady, ktera sit ma, dostane poplatky site a patri mezi retezce. Zbytek (posun, okna, poradi, ocisteni, podil) beze zmeny. Data jen do 2024-12-31."""
import sys,json,time,requests; sys.path.insert(0,"/tmp/claude-0/s/039803612003/scratchpad/lab/m140/oponent")
from pathlib import Path; from datetime import datetime,timezone
O=Path("/tmp/claude-0/s/039803612003/scratchpad/lab/m140/oponent"); f=O/"site.json"
SLUG=dict(ADA="cardano",ALGO="algorand",APE="apechain",APT="aptos",ARB="arbitrum",ASTR="astar",ATOM="cosmoshub",AVAX="avalanche",BCH="bitcoincash",BNB="bsc",BTC="bitcoin",CELO="celo",CHZ="chiliz",DASH="dash",DOGE="doge",DOT="polkadot",EGLD="multiversx",ETC="ethereumclassic",ETH="ethereum",FIL="filecoin",FLOW="flow",FTM="fantom",HBAR="hedera",ICP="icp",IMX="immutable-zkevm",INJ="injective",IOTX="iotex",LTC="litecoin",MANTA="manta",MATIC="polygon",POL="polygon",NEAR="near",OP="op-mainnet",RIF="rootstock",RON="ronin",SCR="scroll",SEI="sei",SOL="solana",STRK="starknet",STX="stacks",SUI="sui",TRX="tron",VIC="viction",WAVES="waves",WLD="world-chain",XLM="stellar",XRP="xrpl",XTZ="tezos",ZEC="zcash",ZK="zksync-era",XMR="monero",KSM="kusama",TON="ton",AR="arweave",ZIL="zilliqa",ONE="harmony",SKL="skale",KLAY="kaia",COTI="coti",GLMR="moonbeam",MOVR="moonriver",METIS="metis",MOVE="movement",MINA="mina",KDA="kadena",ZETA="zetachain",CORE="core",AKT="akash",OSMO="osmosis",ONT="ontology",ROSE="oasis",TAIKO="taiko",HNT="helium",BLAST="blast",SYS="syscoin",TLOS="telos",XDC="xdc",AUCTION=None,VANA="vana",CFX="conflux",KAVA="kava",NEO="neo",EOS="eos")
if not f.exists():
    out={}
    for c,s in SLUG.items():
        if not s: continue
        r=requests.get(f"https://api.llama.fi/summary/fees/{s}",params=dict(excludeTotalDataChartBreakdown="true",dataType="dailyFees"),timeout=40,headers={"User-Agent":"research"})
        if r.status_code!=200: print(c,s,r.status_code); time.sleep(.3); continue
        j=r.json(); 
        if j.get("protocolType")!="chain" and j.get("category")!="Chain": print(c,s,"neni sit",j.get("category")); continue
        x={f"{datetime.fromtimestamp(int(t),timezone.utc):%Y-%m-%d}":float(v) for t,v in j.get("totalDataChart") or [] if v is not None and t<1735689600}
        if x: out[c]=x
        time.sleep(.4)
    f.write_text(json.dumps(out))
net=json.loads(f.read_text()); print("siti",len(net),{c:(min(v),max(v)) for c,v in net.items()})
