"""One-job-at-a-time lock for one knowledge-base data folder (stdlib only).

Shared by the host CLI (scripts/kb.py, imported by path) and the KB service
(the background scanner and POST /reindex). The lock is one file,
``<data>/state/db-job.lock`` on the host and ``/state/db-job.lock`` in the
containers, created atomically with O_CREAT|O_EXCL. Its holder refreshes a
heartbeat; a lock whose heartbeat is older than STALE_SECONDS is stale.

Rules this module enforces:
- A busy lock is waited for or reported, never removed or overridden.
- Only the holder (matching token) refreshes or releases its lock.
- A stale lock is reported; removing it is a person's decision
  (``kb.py lock clear``), except ``reclaim_own_stale``: the service taking
  back a dead ``scan`` or ``reindex`` lock of an earlier service process.
"""
from __future__ import annotations

import contextlib
import json
import os
import socket
import threading
import time
import uuid
from pathlib import Path

LOCK_NAME = "db-job.lock"
STALE_SECONDS = 300
HEARTBEAT_SECONDS = 30
POLL_SECONDS = 30
SERVICE_OWNER = "service"  # the compose service name: stable when the container is re-created
RECLAIM_GRACE_SECONDS = 90  # a waiter gives the service this long to take back its own dead lock


class Busy(Exception):
    """Another job holds a fresh lock."""

    def __init__(self, holder: dict, stale: bool = False):
        self.holder = holder or {}
        self.stale = stale
        super().__init__(describe(self.holder, stale))


def describe(holder: dict, stale: bool = False) -> str:
    job = holder.get("job", "unknown")
    since = holder.get("started_iso", "unknown time")
    if stale:
        return f"stale lock: {job} since {since} (no heartbeat for over {STALE_SECONDS}s); needs a person"
    return f"busy: {job} since {since}"


def lock_path(state_dir) -> Path:
    return Path(state_dir) / LOCK_NAME


def _iso(epoch: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def read(path) -> dict | None:
    """The holder record, None when free. An unreadable file still counts as held."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
        mtime = path.stat().st_mtime
    except FileNotFoundError:
        return None
    except OSError:
        # Unreadable but present: still held. Age it by its mtime when that is readable, so a dead holder
        # turns stale (and clearable) instead of blocking the gate forever.
        try:
            mtime = path.stat().st_mtime
        except OSError:
            return {"job": "unknown"}
        return {"job": "unknown", "heartbeat": mtime, "started_iso": _iso(mtime)}
    unknown = {"job": "unknown", "heartbeat": mtime, "started_iso": _iso(mtime)}  # empty or partly written
    try:
        data = json.loads(text)
    except ValueError:
        return unknown
    return data if isinstance(data, dict) else unknown


def is_stale(holder: dict | None, now: float | None = None) -> bool:
    if not holder:
        return False
    now = time.time() if now is None else now
    beat = holder.get("heartbeat")
    if not isinstance(beat, (int, float)):
        return False
    return now - beat > STALE_SECONDS


class Lock:
    """A held lock. Refresh with heartbeat(), give back with release()."""

    def __init__(self, path: Path, record: dict):
        self.path = Path(path)
        self.record = record
        self.token = record["token"]
        self.job = record["job"]

    def _owned(self) -> bool:
        current = read(self.path)
        return bool(current) and current.get("token") == self.token

    def heartbeat(self, now: float | None = None) -> bool:
        if not self._owned():
            return False
        self.record["heartbeat"] = time.time() if now is None else now
        tmp = self.path.with_name(f".{LOCK_NAME}.{self.token}.tmp")
        tmp.write_text(json.dumps(self.record), encoding="utf-8")
        os.replace(tmp, self.path)
        return True

    def release(self) -> bool:
        if not self._owned():
            return False
        with contextlib.suppress(FileNotFoundError):
            self.path.unlink()
        return True


def try_acquire(path, job: str, owner: str, now: float | None = None) -> Lock:
    """Take the lock now or raise Busy (stale=True when the holder looks dead)."""
    path = Path(path)
    now = time.time() if now is None else now
    record = {"job": job, "owner": owner, "host": socket.gethostname(), "pid": os.getpid(),
              "token": uuid.uuid4().hex, "started": now, "started_iso": _iso(now), "heartbeat": now}
    try:
        fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError:
        holder = read(path) or {"job": "unknown"}
        raise Busy(holder, stale=is_stale(holder, now)) from None
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(record))
    return Lock(path, record)


def acquire(path, job: str, owner: str, wait_seconds: float = 0, poll: float = POLL_SECONDS,
            sleep=time.sleep, on_wait=None) -> Lock:
    """Wait up to wait_seconds for the lock. A stale holder ends the wait at once (needs a person).

    A dead lock of the service gets RECLAIM_GRACE_SECONDS more: a running service takes it back.
    """
    waited = 0.0
    while True:
        try:
            return try_acquire(path, job, owner)
        except Busy as exc:
            grace = exc.stale and exc.holder.get("owner") == SERVICE_OWNER \
                and not is_stale(exc.holder, time.time() - RECLAIM_GRACE_SECONDS)
            if (exc.stale and not grace) or waited >= wait_seconds:
                raise
            if on_wait is not None:
                on_wait(exc)
            step = min(poll, wait_seconds - waited)
            sleep(step)
            waited += step


@contextlib.contextmanager
def held(path, job: str, owner: str, wait_seconds: float = 0, poll: float = POLL_SECONDS,
         sleep=time.sleep, on_wait=None, heartbeat_seconds: float = HEARTBEAT_SECONDS):
    """Hold the lock for the block, refreshing the heartbeat from a daemon thread."""
    lock = acquire(path, job, owner, wait_seconds, poll, sleep, on_wait)
    stop = threading.Event()

    def beat():
        while not stop.wait(heartbeat_seconds):
            try:
                lock.heartbeat()
            except OSError:
                pass

    thread = threading.Thread(target=beat, daemon=True)
    thread.start()
    try:
        yield lock
    finally:
        stop.set()
        thread.join(timeout=5)
        lock.release()


@contextlib.contextmanager
def held_if_free(path, job: str, owner: str, heartbeat_seconds: float = HEARTBEAT_SECONDS):
    """Yield the Lock when free, else None (no waiting). For the service's scan cycles."""
    try:
        ctx = held(path, job, owner, 0, heartbeat_seconds=heartbeat_seconds)
        lock = ctx.__enter__()
    except Busy:
        yield None
        return
    try:
        yield lock
    finally:
        ctx.__exit__(None, None, None)


def reclaim_own_stale(path, job: str, owner: str, now: float | None = None,
                      before: float | None = None) -> dict | None:
    """Remove a stale lock only when it is this owner's own job (the holder died). Returns it, or None.

    With ``before``, only a lock taken earlier than that time: one of an earlier process.
    """
    holder = read(path)
    if not holder or holder.get("job") != job or holder.get("owner") != owner or not is_stale(holder, now):
        return None
    if before is not None and not holder.get("started", before) < before:
        return None
    with contextlib.suppress(FileNotFoundError):
        Path(path).unlink()
    return holder
