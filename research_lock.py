"""Meziprocesové zámky pro výpočetní sloty a registr pokusů."""
from contextlib import contextmanager
import errno
import os
import time

if os.name == "nt":
    import msvcrt
else:
    import fcntl


@contextmanager
def try_lock(path):
    """Zamkne soubor do konce bloku. Obsazený zámek vrátí False bez čekání."""
    with path.open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno not in (errno.EACCES, errno.EAGAIN):
                raise
            yield False
            return
        # Zavření souboru uvolní zámek i při výjimce.
        yield True


@contextmanager
def acquire(*paths):
    """Počká na první volný zámek. Ostatní soubory nezůstanou otevřené."""
    if not paths:
        raise ValueError("Chybí soubor zámku")
    while True:
        for path in paths:
            with try_lock(path) as locked:
                if locked:
                    yield
                    return
        time.sleep(.1)
