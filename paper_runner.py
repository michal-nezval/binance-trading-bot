"""Windows background entry point for the local paper simulations."""
import argparse
from contextlib import contextmanager, redirect_stdout, redirect_stderr
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
RUNTIME = ROOT / "data" / "paper-runtime"
WORKERS = ("bot", "basket", "ws_paper", "paper24", "paper25", "contest24_live")


@contextmanager
def single_instance(path):
    """The OS releases this byte-range lock even on a crash."""
    import msvcrt
    with path.open("a+b") as handle:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except PermissionError:
            yield False
            return
        try:
            yield True
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


class LogStream:
    encoding = "utf-8"

    def __init__(self, logger):
        self.logger = logger
        self.buffered = ""

    def write(self, text):
        self.buffered += text
        while "\n" in self.buffered:
            line, self.buffered = self.buffered.split("\n", 1)
            self.logger.info("%s", line)
        return len(text)

    def flush(self):
        if self.buffered:
            self.logger.info("%s", self.buffered)
            self.buffered = ""


def run_worker(name):
    if name not in WORKERS:
        raise ValueError("Unknown simulation")
    if name == "bot":
        from bot import main
    elif name == "ws_paper":
        from ws_paper import main
    elif name == "paper24":
        from paper24 import main
    elif name == "paper25":
        from paper25 import main
    elif name == "contest24_live":
        from contest24_live import main
    else:
        from basket import main
    sys.argv = [str(ROOT / (name + ".py")), "run"]
    main()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name", choices=WORKERS)
    name = parser.parse_args().name
    os.chdir(ROOT)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    with single_instance(RUNTIME / (name + ".lock")) as acquired:
        if not acquired or (RUNTIME / "paused").exists():
            return 0
        logger = logging.getLogger(name)
        logger.setLevel(logging.INFO)
        handler = RotatingFileHandler(RUNTIME / (name + ".log"), maxBytes=2_000_000,
                                      backupCount=3, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
        output = LogStream(logger)
        with redirect_stdout(output), redirect_stderr(output):
            try:
                logger.info("Starting %s, PID %s", name, os.getpid())
                run_worker(name)
            except Exception:
                logger.exception("Simulation failed")
                return 1
            finally:
                output.flush()
                logger.info("Stopped %s", name)
        return 0


if __name__ == "__main__":
    sys.exit(main())
