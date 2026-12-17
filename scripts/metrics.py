# scripts/metrics.py
"""
Shared metrics module for A Team.
Append-only log: .agent-sync/metrics/YYYY-MM-DD.log
One event per line: ISO-timestamp EVENT_TYPE [args...]
"""
import gzip
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import threading as _threading

try:
    import fcntl as _fcntl
    _HAS_FCNTL = True
except ImportError:
    _HAS_FCNTL = False

# Per-process in-process lock: prevents data loss when multiple threads call
# append_metric() concurrently in the same process (the common case on Windows
# where fcntl is unavailable).
_write_lock = _threading.Lock()
DEFAULT_BASE_DIR = Path(__file__).parent.parent / ".agent-sync"


def append_metric(event: str, base_dir: Path = None) -> None:
    """Append a metric event to today's log file."""
    if base_dir is None:
        base_dir = DEFAULT_BASE_DIR
    metrics_dir = base_dir / "metrics"
    metrics_dir.mkdir(parents=True, exist_ok=True)
    log_file = metrics_dir / f"{date.today()}.log"
    line = f"{datetime.now().isoformat(timespec='seconds')} {event}\n"
    with _write_lock:
        with open(log_file, "a", encoding="utf-8") as f:
            if _HAS_FCNTL:
                _fcntl.flock(f, _fcntl.LOCK_EX)
                f.write(line)
                _fcntl.flock(f, _fcntl.LOCK_UN)
            else:
                f.write(line)


def read_events(days: int, base_dir: Path = None) -> list[str]:
    """Read events from today and the N-1 days before it.

    Use the plain log for each day if present, falling back to its gzip archive.
    Return non-empty lines in file order, starting with the most recent day.
    """
    if base_dir is None:
        base_dir = DEFAULT_BASE_DIR
    metrics_dir = base_dir / "metrics"
    events = []
    for i in range(days):
        d = date.today() - timedelta(days=i)
        log_file = metrics_dir / f"{d}.log"
        try:
            stream = log_file.open(encoding="utf-8")
        except FileNotFoundError:
            try:
                stream = gzip.open(log_file.with_suffix(".log.gz"), "rt", encoding="utf-8")
            except FileNotFoundError:
                continue
        with stream as f:
            for line in f:
                line = line.strip()
                if line:
                    events.append(line)
    return events


if __name__ == "__main__":
    # Called directly from hooks: python metrics.py session_start
    if len(sys.argv) > 1:
        append_metric(" ".join(sys.argv[1:]))
