"""Tests for the knowledge base's one-job lock (kb/service/job_lock.py) and where kb.py and the service use it.

No Docker, no network beyond a local fake service.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
SERVICE_DIR = REPO / "kb" / "service"
if str(SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(SERVICE_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import job_lock  # noqa: E402
import kb_core  # noqa: E402
import service  # noqa: E402
from test_kb_cli import KBTestCase, FakeService, kb  # noqa: E402


class JobLockTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = job_lock.lock_path(self._tmp.name)

    def test_one_holder_at_a_time_and_release_frees(self):
        lock = job_lock.try_acquire(self.path, "index", "host")
        with self.assertRaises(job_lock.Busy) as ctx:
            job_lock.try_acquire(self.path, "backup", "host")
        self.assertFalse(ctx.exception.stale)
        self.assertIn("busy: index", str(ctx.exception))
        self.assertTrue(lock.release())
        self.assertIsNone(job_lock.read(self.path))
        job_lock.try_acquire(self.path, "backup", "host").release()

    def test_only_the_holder_refreshes_or_releases(self):
        lock = job_lock.try_acquire(self.path, "index", "host")
        other = job_lock.Lock(self.path, {"token": "not-mine", "job": "x"})
        self.assertFalse(other.release())
        self.assertFalse(other.heartbeat())
        self.assertTrue(self.path.exists())
        self.assertTrue(lock.heartbeat(now=lock.record["started"] + 10))
        self.assertEqual(job_lock.read(self.path)["heartbeat"], lock.record["started"] + 10)
        lock.release()

    def test_stale_lock_is_reported_never_taken(self):
        lock = job_lock.try_acquire(self.path, "backup", "host")
        later = lock.record["heartbeat"] + job_lock.STALE_SECONDS + 1
        with self.assertRaises(job_lock.Busy) as ctx:
            job_lock.try_acquire(self.path, "index", "host", now=later)
        self.assertTrue(ctx.exception.stale)
        self.assertIn("needs a person", str(ctx.exception))
        self.assertTrue(self.path.exists())

    def test_acquire_waits_then_gives_up_without_touching_the_lock(self):
        job_lock.try_acquire(self.path, "index", "host")
        slept = []
        with self.assertRaises(job_lock.Busy):
            job_lock.acquire(self.path, "backup", "host", wait_seconds=90, poll=30, sleep=slept.append)
        self.assertEqual(slept, [30, 30, 30])
        self.assertEqual(job_lock.read(self.path)["job"], "index")

    def test_acquire_succeeds_when_the_holder_finishes(self):
        lock = job_lock.try_acquire(self.path, "scan", "service")
        got = job_lock.acquire(self.path, "backup", "host", wait_seconds=60, poll=30,
                               sleep=lambda s: lock.release())
        self.assertEqual(job_lock.read(self.path)["job"], "backup")
        got.release()

    def test_unreadable_lock_counts_as_held_and_ages_by_mtime(self):
        self.path.write_text("", encoding="utf-8")
        with self.assertRaises(job_lock.Busy) as ctx:
            job_lock.try_acquire(self.path, "index", "host")
        self.assertFalse(ctx.exception.stale)
        old = self.path.stat().st_mtime - job_lock.STALE_SECONDS - 5
        os.utime(self.path, (old, old))
        self.assertTrue(job_lock.is_stale(job_lock.read(self.path)))

    def test_lock_that_cannot_be_read_still_ages_by_mtime(self):
        self.path.write_text('{"job": "index"}', encoding="utf-8")
        old = self.path.stat().st_mtime - job_lock.STALE_SECONDS - 5
        os.utime(self.path, (old, old))
        real_read_text = Path.read_text

        def deny(self_path, *a, **kw):
            if self_path == self.path:
                raise PermissionError("denied")
            return real_read_text(self_path, *a, **kw)

        with mock.patch.object(Path, "read_text", deny):
            holder = job_lock.read(self.path)
        self.assertEqual(holder["job"], "unknown")
        self.assertTrue(job_lock.is_stale(holder))

    def test_held_releases_on_error_and_held_if_free_skips_when_busy(self):
        with self.assertRaises(RuntimeError):
            with job_lock.held(self.path, "index", "host"):
                raise RuntimeError("boom")
        self.assertIsNone(job_lock.read(self.path))
        holder = job_lock.try_acquire(self.path, "backup", "host")
        with job_lock.held_if_free(self.path, "scan", "service") as lock:
            self.assertIsNone(lock)
        self.assertEqual(job_lock.read(self.path)["job"], "backup")
        holder.release()
        with job_lock.held_if_free(self.path, "scan", "service") as lock:
            self.assertEqual(job_lock.read(self.path)["job"], "scan")
        self.assertIsNone(job_lock.read(self.path))

    def test_waiter_gives_the_service_time_to_take_back_its_dead_lock(self):
        for owner, age, waits in (("service", 1, True), ("service", job_lock.RECLAIM_GRACE_SECONDS + 5, False),
                                  ("host", 1, False)):
            with self.subTest(owner=owner, age=age):
                self.path.unlink(missing_ok=True)
                lock = job_lock.try_acquire(self.path, "scan", owner)
                lock.heartbeat(now=lock.record["heartbeat"] - job_lock.STALE_SECONDS - age)
                if waits:
                    job_lock.acquire(self.path, "index", "host", wait_seconds=60, sleep=lambda _s: self.path.unlink())
                    self.assertEqual(job_lock.read(self.path)["job"], "index")
                else:
                    with self.assertRaises(job_lock.Busy):
                        job_lock.acquire(self.path, "index", "host", wait_seconds=60,
                                         sleep=mock.Mock(side_effect=AssertionError("must not wait")))

    def test_reclaim_only_own_stale_scan_lock(self):
        lock = job_lock.try_acquire(self.path, "scan", "service")
        fresh_now = lock.record["heartbeat"] + 1
        stale_now = lock.record["heartbeat"] + job_lock.STALE_SECONDS + 1
        self.assertIsNone(job_lock.reclaim_own_stale(self.path, "scan", "service", now=fresh_now))
        self.assertIsNone(job_lock.reclaim_own_stale(self.path, "scan", "host", now=stale_now))
        self.assertIsNone(job_lock.reclaim_own_stale(self.path, "index", "service", now=stale_now))
        self.assertTrue(self.path.exists())
        self.assertEqual(job_lock.reclaim_own_stale(self.path, "scan", "service", now=stale_now)["job"], "scan")
        self.assertFalse(self.path.exists())

    def test_backup_lock_is_never_reclaimed_by_the_service(self):
        lock = job_lock.try_acquire(self.path, "backup", "host")
        stale_now = lock.record["heartbeat"] + job_lock.STALE_SECONDS + 1
        self.assertIsNone(job_lock.reclaim_own_stale(self.path, "scan", "service", now=stale_now))
        self.assertTrue(self.path.exists())


class ServiceGateTests(unittest.TestCase):
    class Scanner:
        def __init__(self):
            self.calls = 0

        def scan(self, delete_missing=True):
            self.calls += 1
            return {"indexed": ["a.md"]}

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = job_lock.lock_path(self._tmp.name)
        self.scanner = self.Scanner()
        self.app = service.KBApp(mock.Mock(), kb_core.ServiceConfig(), self.scanner, self.path)

    def test_reindex_answers_busy_while_another_job_holds_the_lock(self):
        holder = job_lock.try_acquire(self.path, "backup", "host")
        self.assertEqual(self.app.reindex({}), {"indexed": [], "busy": "backup"})
        self.assertEqual(self.scanner.calls, 0)
        holder.release()
        self.assertEqual(self.app.reindex({}), {"indexed": ["a.md"]})
        self.assertIsNone(job_lock.read(self.path))

    def test_background_scan_skips_while_busy(self):
        holder = job_lock.try_acquire(self.path, "index", "host")
        stop = threading.Event()
        stop.set()  # one pass: the loop body runs only while not set, so run it by hand
        with mock.patch.object(stop, "is_set", side_effect=[False, True]):
            service._background_scan(self.scanner, 0, stop, self.path)
        self.assertEqual(self.scanner.calls, 0)
        holder.release()
        with mock.patch.object(stop, "is_set", side_effect=[False, True]):
            service._background_scan(self.scanner, 0, stop, self.path)
        self.assertEqual(self.scanner.calls, 1)
        self.assertIsNone(job_lock.read(self.path))

    def _one_scan_cycle(self):
        stop = mock.Mock()
        stop.is_set.side_effect = [False, True]
        self.scanner.calls = 0
        service._background_scan(self.scanner, 0, stop, self.path)
        return self.scanner.calls

    def _lock(self, job, owner, age):
        """A lock taken and last refreshed ``age`` seconds ago."""
        self.path.unlink(missing_ok=True)
        lock = job_lock.try_acquire(self.path, job, owner)
        lock.record["started"] -= age
        lock.heartbeat(now=lock.record["started"])

    def test_background_scan_takes_back_a_dead_lock_of_an_earlier_service(self):
        dead = job_lock.STALE_SECONDS + 1
        for job, owner, age, scans in (("scan", "service", 1, 0), ("scan", "service", dead, 1),
                                       ("reindex", "service", 1, 0), ("reindex", "service", dead, 1),
                                       ("index", "host", dead, 0), ("backup", "host", dead, 0)):
            with self.subTest(job=job, age=age):
                self._lock(job, owner, age)
                self.assertEqual(self._one_scan_cycle(), scans)
                self.assertEqual(self.path.exists(), not scans)

    def test_background_scan_recovers_when_the_lock_turns_stale_while_it_runs(self):
        self._lock("scan", "service", 1)
        passes = []

        def is_set():
            passes.append(self.scanner.calls)
            if len(passes) == 2:
                self._lock("scan", "service", job_lock.STALE_SECONDS + 1)
            return len(passes) > 2

        stop = mock.Mock(is_set=is_set)
        service._background_scan(self.scanner, 0, stop, self.path)
        self.assertEqual(passes, [0, 0, 1])

    def test_own_reindex_that_looks_stale_after_a_sleep_is_kept(self):
        lock = job_lock.try_acquire(self.path, "reindex", "service")
        lock.heartbeat(now=lock.record["started"] - job_lock.STALE_SECONDS - 1)
        service._reclaim_dead_locks(self.path, started=lock.record["started"] - 5)
        self.assertTrue(self.path.exists())


class CliGateTests(KBTestCase):
    def hold(self, job="backup"):
        return job_lock.try_acquire(kb.lock_file(kb.load_config()), job, "host")

    def test_index_waits_then_exits_busy(self):
        self.make_corpus()
        holder = self.hold("backup")
        with mock.patch.object(kb, "run_cmd", side_effect=AssertionError("must not run while busy")):
            rc, _, errtext = self.run_main("index")
        self.assertEqual(rc, kb.EXIT_BUSY)
        self.assertIn("busy: backup", errtext)
        self.assertEqual(job_lock.read(holder.path)["job"], "backup")  # never removed

    def test_index_takes_and_releases_the_lock(self):
        self.make_corpus()
        seen = []

        def fake(cmd, **kw):
            seen.append(job_lock.read(kb.lock_file(kb.load_config()))["job"])
            return subprocess.CompletedProcess(cmd, 0, "", "")

        with mock.patch.object(kb, "run_cmd", fake):
            self.assertEqual(self.run_main("index")[0], 0)
        self.assertEqual(seen, ["index"])
        self.assertIsNone(job_lock.read(kb.lock_file(kb.load_config())))

    def test_up_and_down_refuse_during_a_live_backup_but_repair_after_a_stale_one(self):
        self.make_corpus()
        holder = self.hold("backup")
        with mock.patch.object(kb, "run_cmd", side_effect=AssertionError("must not run")):
            self.assertEqual(self.run_main("up")[0], kb.EXIT_BUSY)
            self.assertEqual(self.run_main("down")[0], kb.EXIT_BUSY)
        record = job_lock.read(holder.path)
        record["heartbeat"] -= job_lock.STALE_SECONDS + 1
        holder.path.write_text(json.dumps(record), encoding="utf-8")
        kb.backup_marker(kb.load_config()).write_text("{}", encoding="utf-8")
        with mock.patch.object(kb, "run_cmd", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "", "")):
            rc, text, _ = self.run_main("up")
        self.assertEqual(rc, 0)
        self.assertIn("unfinished backup", text)
        self.assertFalse(kb.backup_marker(kb.load_config()).exists())
        self.assertTrue(holder.path.exists())  # up never clears a lock

    def test_up_is_allowed_while_an_index_runs(self):
        self.make_corpus()
        self.hold("index")
        with mock.patch.object(kb, "run_cmd", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "", "")):
            self.assertEqual(self.run_main("up")[0], 0)

    def test_lock_clear_only_removes_a_stale_lock(self):
        holder = self.hold("index")
        rc, _, errtext = self.run_main("lock", "clear")
        self.assertEqual(rc, kb.EXIT_BUSY)
        self.assertTrue(holder.path.exists())
        record = job_lock.read(holder.path)
        record["heartbeat"] -= job_lock.STALE_SECONDS + 1
        holder.path.write_text(json.dumps(record), encoding="utf-8")
        rc, text, _ = self.run_main("lock", "status")
        self.assertIn("stale lock: index", text)
        rc, text, _ = self.run_main("lock", "clear")
        self.assertEqual(rc, 0)
        self.assertFalse(holder.path.exists())

    def test_scheduled_run_logs_skipped_when_busy(self):
        self.make_corpus()
        self.hold("backup")
        with mock.patch.object(kb, "run_cmd", side_effect=AssertionError("must not run")):
            rc, text, _ = self.run_main("scheduled-run")
        self.assertEqual(rc, 0)
        self.assertIn("skipped busy: backup", text)
        log = (self.data / "state" / "schedule.log").read_text(encoding="utf-8")
        self.assertIn("skipped", log)

    def test_add_writes_under_the_lock_and_reindexes_after_release(self):
        with FakeService() as svc:
            self.use_service(svc)
            path = kb.lock_file(kb.load_config())
            states = []
            real = kb.http_json

            def spy(cfg, method, p, payload=None, timeout=10):
                if p == "/reindex":
                    states.append(job_lock.read(path))
                return real(cfg, method, p, payload, timeout)

            with mock.patch.object(kb, "http_json", spy):
                rc, _, _ = self.run_main("add", "-", "--title", "Gate test", stdin="# Gate\nbody text here\n")
        self.assertEqual(rc, 0)
        self.assertEqual(states, [None])

    def test_add_refuses_when_busy_and_writes_nothing(self):
        self.hold("backup")
        with FakeService() as svc:
            self.use_service(svc)
            rc, _, _ = self.run_main("add", "-", "--title", "Gate test", stdin="# Gate\nbody text here\n")
        self.assertEqual(rc, kb.EXIT_BUSY)
        self.assertEqual(list((self.data / "inbox").iterdir()), [])

    def test_doctor_reports_stale_lock_and_unfinished_backup(self):
        holder = self.hold("backup")
        record = job_lock.read(holder.path)
        record["heartbeat"] -= job_lock.STALE_SECONDS + 1
        holder.path.write_text(json.dumps(record), encoding="utf-8")
        kb.backup_marker(kb.load_config()).write_text("{}", encoding="utf-8")
        rc, text, _ = self.run_main("doctor")
        self.assertEqual(rc, 1)
        self.assertIn("FAIL one-job lock - stale lock: backup", text)
        self.assertIn("FAIL no unfinished backup", text)


if __name__ == "__main__":
    unittest.main()
