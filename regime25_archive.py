"""Additional first-of-month sessions and a single day missing from monthly kline files."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from zipfile import ZipFile
from archive25 import REGIME_CHECK,ROOT,MARKETS,DATE,fetch
from exit25_archive import acquire
from ws_paper import ASSETS


def lower_priority():
    """Keep offline research below the priority of the live paper workers."""
    import os
    if os.name=='nt':
        import ctypes
        import subprocess
        kernel=ctypes.WinDLL("kernel32",use_last_error=True)
        kernel.GetCurrentProcess.restype=ctypes.c_void_p
        kernel.SetPriorityClass.argtypes=[ctypes.c_void_p,ctypes.c_uint32]
        # Windows Task Scheduler already launches the five paper workers at BelowNormal.
        if not kernel.SetPriorityClass(kernel.GetCurrentProcess(),subprocess.IDLE_PRIORITY_CLASS):
            raise ctypes.WinError(ctypes.get_last_error())
    elif hasattr(os,'nice'):
        os.nice(5)


def december(asset,download=False):
    if asset not in ASSETS:
        raise ValueError(asset)
    pair=asset+'USDT'
    path=ROOT/f'{pair}-15m-{DATE}.zip'
    digest=path.with_suffix('.zip.CHECKSUM')
    if download and not (path.exists() and digest.exists()):
        url=f'https://data.binance.vision/data/spot/daily/klines/{pair}/15m/{path.name}'
        sig=fetch(url+'.CHECKSUM',512)
        body=fetch(url,200000)
        if sha256(body).hexdigest()!=sig.decode('ascii').split()[0]:
            raise ValueError(path.name)
        ROOT.mkdir(exist_ok=True,parents=True)
        path.write_bytes(body)
        digest.write_bytes(sig)
    if sha256(path.read_bytes()).hexdigest()!=digest.read_text(encoding='ascii').split()[0]:
        raise ValueError(path.name)
    with ZipFile(path) as arc:
        return arc.read(path.stem+'.csv').decode('ascii')


if __name__=='__main__':
    lower_priority()
    with ThreadPoolExecutor(max_workers=2) as pool:
        candles=list(pool.map(december,ASSETS,[True]*len(ASSETS)))
        pairs=list(pool.map(acquire,[(d,a) for d in REGIME_CHECK for a in MARKETS]))
        print('Checked',len(candles),'candles files and',sum(pairs),'pairs')
        if not all(pairs):
            raise SystemExit(1)
