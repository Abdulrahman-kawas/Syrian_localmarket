"""Run the whole test suite in parallel: ``python -m tests.parallel``.

The tests empty their database, so every runner owns one (``<name>_1``, ``<name>_2``, ...,
created when missing) and takes the next test file as soon as it is free. The same command
runs in CI. Further arguments go to pytest, e.g. ``python -m tests.parallel -- -x``.
"""

from __future__ import annotations

import argparse
import os
import queue
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from sqlalchemy import make_url

HERE = Path(__file__).resolve().parent
DEFAULT_URL = "postgresql+psycopg2://localmarket:localmarket@localhost:5432/localmarket_test"
_SUMMARY = re.compile(r"^(.*\d+ (?:passed|failed|errors?|skipped).*) in [\d.]+s", re.MULTILINE)
# Longer than their size suggests, so they start first.
_SLOW = ("test_accounts", "test_feed", "test_demo", "test_rate_limit")


def _order(file: Path) -> tuple[bool, int]:
    return file.stem in _SLOW, file.stat().st_size


def _run(
    number: int,
    files: queue.SimpleQueue[Path],
    options: list[str],
    results: list[str],
    failed: list[str],
) -> None:
    url = make_url(os.environ.get("TEST_DATABASE_URL") or DEFAULT_URL)
    own = url.set(database=f"{url.database}_{number}").render_as_string(hide_password=False)
    while True:
        try:
            file = files.get_nowait()
        except queue.Empty:
            return
        began = time.monotonic()
        done = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(file), *options],
            cwd=HERE.parent,
            env=os.environ | {"TEST_DATABASE_URL": own},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )
        found = _SUMMARY.findall(done.stdout)
        result = found[-1] if found else "no result"
        print(f"{file.stem:<22} {time.monotonic() - began:5.1f} s  {result}", flush=True)
        results.append(result)
        # A skipped test proves nothing, so it counts as a failure here.
        if done.returncode != 0 or "skipped" in result:
            failed.append(f"{file.name}\n{done.stdout}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runners", type=int, default=os.cpu_count() or 2)
    parser.add_argument("options", nargs="*", help="passed on to pytest, after --")
    chosen = parser.parse_args()

    files: queue.SimpleQueue[Path] = queue.SimpleQueue()
    # The longest first, so that none is left for the end.
    for file in sorted(HERE.glob("test_*.py"), key=_order, reverse=True):
        files.put(file)
    results: list[str] = []
    failed: list[str] = []
    began = time.monotonic()
    runners = [
        threading.Thread(target=_run, args=(number, files, chosen.options, results, failed))
        for number in range(1, chosen.runners + 1)
    ]
    for runner in runners:
        runner.start()
    for runner in runners:
        runner.join()
    for output in failed:
        print(f"\n{'=' * 30} {output}")
    passed = sum(int(n) for result in results for n in re.findall(r"(\d+) passed", result))
    print(
        f"\n{passed} tests passed in {time.monotonic() - began:.0f} s; "
        f"{len(failed)} of {len(results)} files failed"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
