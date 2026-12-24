import io
import json
import subprocess
import sys
import unittest
from contextlib import nullcontext, redirect_stdout
from datetime import datetime
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from research_lock import acquire, try_lock


class ResearchLockTest(unittest.TestCase):
    def test_other_process_excluded_and_exception_releases_lock(self):
        probe = """from research_lock import try_lock
from pathlib import Path
import sys
with try_lock(Path(sys.argv[1])) as locked:
    print(int(locked))
"""
        with TemporaryDirectory() as folder:
            path = Path(folder) / "registry.lock"

            def available():
                return subprocess.check_output(
                    [sys.executable, "-E", "-s", "-c", probe, str(path)],
                    cwd=Path(__file__).parent, text=True, timeout=15
                ).strip()

            with self.assertRaisesRegex(RuntimeError, "stop"):
                with acquire(path):
                    self.assertEqual(available(), "0")
                    raise RuntimeError("stop")
            self.assertEqual(available(), "1")

    def test_next_slot_and_wait_for_release(self):
        with TemporaryDirectory() as folder:
            first, second = [Path(folder) / f"slot{i}.lock" for i in range(2)]
            with acquire(first):
                with acquire(first, second):
                    with try_lock(second) as free:
                        self.assertFalse(free)
            with patch("research_lock.try_lock", side_effect=[nullcontext(False), try_lock(first)]), \
                    patch("research_lock.time.sleep") as wait:
                with acquire(first):
                    wait.assert_called_once()

    @unittest.skipUnless(find_spec("pandas"), "Potřebuje pandas")
    def test_czech_registry_roundtrip_and_limit(self):
        import eu106
        lab = eu106.Eu.__new__(eu106.Eu)
        with TemporaryDirectory() as folder, patch.object(eu106, "LAB", Path(folder)), redirect_stdout(io.StringIO()):
            log = Path(folder) / "registry.jsonl"
            log.touch()
            lab.log("X", "měření", [], note="částečně", limit=1)
            lab.log("X", "měření", [], limit=1)
            with self.assertRaises(SystemExit):
                lab.log("X", "další", [], limit=1)
            rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0]["note"], "částečně")
            datetime.strptime(rows[0]["at"], "%Y-%m-%d %H:%M:%S")
