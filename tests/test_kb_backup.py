"""Tests for `kb.py backup` and its scheduler entry: docker is faked, nothing real is stopped or copied."""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
REPO = Path(__file__).resolve().parents[1]
if str(REPO / "kb" / "service") not in sys.path:
    sys.path.insert(0, str(REPO / "kb" / "service"))

import job_lock  # noqa: E402
from test_kb_cli import KBTestCase, FakeService, kb  # noqa: E402


def proc(cmd, rc=0, stdout=""):
    return subprocess.CompletedProcess(cmd, rc, stdout, "")


class FakeDocker:
    """Answers the docker commands the backup runs; records their order."""

    def __init__(self, staging: Path, count=7, chroma_state="false 0 false", stop_rc=0, integrity="ok",
                 lock_path=None):
        self.staging = staging
        self.count = count
        self.chroma_state = chroma_state
        self.stop_rc = stop_rc
        self.integrity = integrity
        self.lock_path = lock_path
        self.calls = []
        self.lock_during_tar = None

    def __call__(self, cmd, **kw):
        cmd = list(cmd)
        self.calls.append(cmd)
        if cmd[:2] == ["docker", "info"] or cmd[:3] == ["docker", "image", "inspect"]:
            return proc(cmd)
        if cmd[:2] == ["docker", "ps"]:
            return proc(cmd, stdout="")
        if cmd[:2] == ["docker", "inspect"]:
            return proc(cmd, stdout=self.chroma_state + "\n")
        if cmd[0] == "git":
            return proc(cmd, stdout="abc1234\n")
        if cmd[:2] == ["docker", "run"]:
            script = cmd[cmd.index("-c") + 1]
            argv = cmd[cmd.index("-c") + 2:]
            if script == kb.SIZE_SCRIPT:
                return proc(cmd, stdout="1000\n")
            if script == kb.TAR_SCRIPT:
                self.lock_during_tar = job_lock.read(self.lock_path) if self.lock_path else None
                name = Path(argv[0]).name
                (self.staging / name).write_bytes(b"fake-archive")
                return proc(cmd, stdout=json.dumps(["chroma", "inbox", "archive"]) + "\n")
            if script == kb.VERIFY_SCRIPT:
                return proc(cmd, stdout=json.dumps({"integrity": self.integrity, "count": self.count}) + "\n")
        if cmd[:2] == ["docker", "compose"]:
            if "stop" in cmd:
                return proc(cmd, rc=self.stop_rc)
            return proc(cmd)
        raise AssertionError(cmd)

    def index_of(self, predicate):
        return next(i for i, c in enumerate(self.calls) if predicate(c))


class BackupTests(KBTestCase):
    def setUp(self):
        super().setUp()
        self.make_corpus()
        self.dest = self.tmp / "drive" / "kb-backups" / "xtam"
        self.dest.mkdir(parents=True)
        self.staging = self.tmp / "staging"
        (self.tmp / "kb.env").write_text(
            f"LLM_KB_BACKUP_DIR={self.dest}\nLLM_KB_BACKUP_NAME=xtam\nLLM_KB_BACKUP_STAGING={self.staging}\n",
            encoding="utf-8")

    def run_backup(self, docker, *extra):
        with FakeService() as svc:  # /health reports chunks=7
            self.use_service(svc)
            with mock.patch.object(kb, "run_cmd", docker):
                return self.run_main("backup", *extra)

    def test_ok_stops_copies_restarts_verifies_and_publishes_manifest_last(self):
        docker = FakeDocker(self.staging, lock_path=kb.lock_file(kb.load_config()))
        rc, text, _ = self.run_backup(docker)
        self.assertEqual(rc, 0, text)
        names = sorted(p.name for p in self.dest.iterdir())
        self.assertEqual(len(names), 3)
        archive = next(n for n in names if n.endswith(".tar.gz"))
        self.assertTrue(archive.startswith("xtam-"))
        self.assertIn(archive + ".sha256", names)
        manifest = json.loads(next(self.dest.glob("*.manifest.json")).read_text(encoding="utf-8"))
        self.assertEqual(manifest["chunks"], 7)
        self.assertEqual(manifest["archive"], archive)
        self.assertEqual(manifest["chroma_image"], "chromadb/chroma:1.0.15")
        self.assertEqual(list(self.staging.glob("*.tar.gz")), [])  # own staging copy removed after publish
        stop = docker.index_of(lambda c: c[:2] == ["docker", "compose"] and "stop" in c)
        tar = docker.index_of(lambda c: c[:2] == ["docker", "run"] and kb.TAR_SCRIPT in c)
        up = docker.index_of(lambda c: c[:2] == ["docker", "compose"] and "up" in c)
        verify = docker.index_of(lambda c: c[:2] == ["docker", "run"] and kb.VERIFY_SCRIPT in c)
        self.assertLess(stop, tar)
        self.assertLess(tar, up)
        self.assertLess(up, verify)
        stop_cmd = docker.calls[stop]
        self.assertEqual(stop_cmd[stop_cmd.index("-t") + 1], str(kb.TIMEOUT_STOP))
        tar_cmd = docker.calls[tar]
        self.assertIn(f"{self.data.as_posix()}:/src:ro", tar_cmd)  # live data mounted read-only
        self.assertIn("--network", tar_cmd)
        self.assertEqual(docker.lock_during_tar["job"], "backup")
        self.assertIsNone(job_lock.read(kb.lock_file(kb.load_config())))
        self.assertFalse(kb.backup_marker(kb.load_config()).exists())
        self.assertIn(" ok ", (self.data / "state" / "backup.log").read_text(encoding="utf-8"))

    def test_count_mismatch_publishes_nothing_and_keeps_the_copy(self):
        docker = FakeDocker(self.staging, count=6)
        rc, text, _ = self.run_backup(docker)
        self.assertEqual(rc, 1)
        self.assertIn("copy check failed", text)
        self.assertEqual(list(self.dest.iterdir()), [])
        self.assertEqual(len(list((self.staging / "failed").glob("*.tar.gz"))), 1)

    def test_failed_restart_is_an_error_even_after_a_good_copy(self):
        docker = FakeDocker(self.staging)
        original = docker.__call__

        def up_fails(cmd, **kw):
            c = list(cmd)
            if c[:2] == ["docker", "compose"] and "up" in c:
                docker.calls.append(c)
                return proc(c, rc=1)
            return original(cmd, **kw)

        rc, text, _ = self.run_backup(up_fails)
        self.assertEqual(rc, 1)
        self.assertIn("run kb.py up", text)
        self.assertTrue(kb.backup_marker(kb.load_config()).exists())
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_bad_integrity_publishes_nothing(self):
        rc, _, _ = self.run_backup(FakeDocker(self.staging, integrity="*** corrupt"))
        self.assertEqual(rc, 1)
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_killed_chroma_means_no_copy_but_the_stack_restarts(self):
        docker = FakeDocker(self.staging, chroma_state="false 137 false")
        rc, text, _ = self.run_backup(docker)
        self.assertEqual(rc, 1)
        self.assertIn("no copy taken", text)
        self.assertFalse(any(c[:2] == ["docker", "run"] and kb.TAR_SCRIPT in c for c in docker.calls))
        self.assertTrue(any(c[:2] == ["docker", "compose"] and "up" in c for c in docker.calls))
        self.assertEqual(list(self.dest.iterdir()), [])

    def test_busy_lock_skips_with_exit_75_and_touches_nothing(self):
        holder = job_lock.try_acquire(kb.lock_file(kb.load_config()), "index", "host")
        docker = FakeDocker(self.staging)
        rc, text, _ = self.run_backup(docker, "--wait-minutes", "0")
        self.assertEqual(rc, kb.EXIT_BUSY)
        self.assertIn("skipped busy: index", text)
        self.assertEqual(docker.calls, [])
        self.assertTrue(holder.path.exists())

    def test_running_ingest_container_skips(self):
        docker = FakeDocker(self.staging)
        original = docker.__call__

        def with_ingest(cmd, **kw):
            if list(cmd)[:2] == ["docker", "ps"]:
                return proc(cmd, stdout="abc123\n")
            return original(cmd, **kw)

        rc, text, _ = self.run_backup(with_ingest)
        self.assertEqual(rc, kb.EXIT_BUSY)
        self.assertIn("ingest container is running", text)

    def test_staging_inside_the_synced_folder_is_refused(self):
        (self.tmp / "kb.env").write_text(
            f"LLM_KB_BACKUP_DIR={self.dest}\nLLM_KB_BACKUP_STAGING={self.dest / 'work'}\n", encoding="utf-8")
        rc, _, errtext = self.run_backup(FakeDocker(self.staging))
        self.assertEqual(rc, 2)
        self.assertIn("outside LLM_KB_BACKUP_DIR", errtext)

    def test_unconfigured_backup_is_a_setup_error(self):
        (self.tmp / "kb.env").write_text("", encoding="utf-8")
        rc, _, errtext = self.run_backup(FakeDocker(self.staging))
        self.assertEqual(rc, 2)
        self.assertIn("LLM_KB_BACKUP_DIR", errtext)

    def test_doctor_reports_backup_age(self):
        self.assertEqual(self.run_backup(FakeDocker(self.staging))[0], 0)
        with mock.patch.object(kb, "run_cmd", lambda cmd, **kw: proc(cmd)):
            _, text, _ = self.run_main("doctor")
        self.assertIn("ok   recent verified backup - 0 h old", text)


class BackupScheduleTests(KBTestCase):
    def fake_crontab(self, store):
        def fake(cmd, **kw):
            if cmd[:2] == ["crontab", "-l"]:
                return proc(cmd, stdout=store["tab"])
            if cmd[:2] == ["crontab", "-"]:
                store["tab"] = kw["input"]
                return proc(cmd)
            raise AssertionError(cmd)
        return fake

    def test_backup_entry_is_daily_and_independent_of_the_sync_entry(self):
        (self.tmp / "kb.env").write_text(f"LLM_KB_BACKUP_DIR={self.tmp / 'dest'}\n", encoding="utf-8")
        store = {"tab": "0 1 * * * /bin/other\n"}
        with mock.patch.object(kb, "run_cmd", self.fake_crontab(store)), \
                mock.patch.object(kb, "detect_os", return_value="Linux"):
            self.assertEqual(self.run_main("schedule", "install")[0], 0)
            self.assertEqual(self.run_main("schedule", "install", "--job", "backup", "--at", "02:30")[0], 0)
            backup = [l for l in store["tab"].splitlines() if l.endswith(kb.BACKUP_CRON_MARKER)]
            self.assertEqual(len(backup), 1)
            self.assertTrue(backup[0].startswith("30 2 * * 0-6 "))
            self.assertIn("kb.py backup", backup[0])
            self.assertEqual(self.run_main("schedule", "remove")[0], 0)  # the sync entry only
            self.assertIn(kb.BACKUP_CRON_MARKER, store["tab"])
            self.assertNotIn(kb.CRON_MARKER + "\n", store["tab"])
            self.assertEqual(self.run_main("schedule", "status", "--job", "backup")[0], 0)
            self.assertEqual(self.run_main("schedule", "remove", "--job", "backup")[0], 0)
            self.assertEqual(store["tab"], "0 1 * * * /bin/other\n")

    def test_reinstall_keeps_the_backup_time_on_windows(self):
        (self.tmp / "kb.env").write_text(f"LLM_KB_BACKUP_DIR={self.tmp / 'dest'}\n", encoding="utf-8")
        created = []

        def fake(cmd, **kw):
            if cmd[:2] == ["schtasks", "/Query"]:
                return proc(cmd, stdout='"\\llm-toolkit-kb-backup","x"\n')
            if cmd[:2] == ["schtasks", "/Create"]:
                created.append(cmd)
            return proc(cmd)

        with mock.patch.object(kb, "run_cmd", fake), mock.patch.object(kb, "detect_os", return_value="Windows"):
            self.assertEqual(self.run_main("schedule", "install", "--job", "backup", "--at", "04:15")[0], 0)
            created.clear()
            kb.reinstall_schedule(kb.load_config())
        backup = [c for c in created if "llm-toolkit-kb-backup" in c]
        self.assertEqual(backup[0][backup[0].index("/ST") + 1], "04:15")

    def test_backup_entry_needs_a_destination(self):
        with mock.patch.object(kb, "run_cmd", side_effect=AssertionError("must not run")), \
                mock.patch.object(kb, "detect_os", return_value="Linux"):
            rc, _, errtext = self.run_main("schedule", "install", "--job", "backup")
        self.assertEqual(rc, 2)
        self.assertIn("LLM_KB_BACKUP_DIR", errtext)

    def test_launchd_and_schtasks_use_their_own_names(self):
        cmd = ["/py", "/kb.py", "backup"]
        plist = kb.make_launchd_plist("2", "0-6", cmd, "/l", label=kb.BACKUP_LAUNCHD_LABEL, minute=30)
        self.assertEqual(plist["Label"], "dev.llm-toolkit.kb-backup")
        self.assertEqual({i["Minute"] for i in plist["StartCalendarInterval"]}, {30})
        self.assertEqual(len(plist["StartCalendarInterval"]), 7)
        task = kb.make_schtasks_args("2", "0-6", cmd, task=kb.BACKUP_WIN_TASK, minute=30)[0]
        self.assertEqual(task[task.index("/TN") + 1], "llm-toolkit-kb-backup")
        self.assertEqual(task[task.index("/ST") + 1], "02:30")
        self.assertEqual(kb.parse_win_tasks('"\\llm-toolkit-kb-backup","x"\n"\\llm-toolkit-kb-sync","y"\n'),
                         ["llm-toolkit-kb-sync"])

    def test_parse_at(self):
        self.assertEqual(kb.parse_at("02:30"), (2, 30))
        for bad in ("2", "24:00", "02:60", "x"):
            with self.assertRaises(kb.KBError):
                kb.parse_at(bad)


if __name__ == "__main__":
    unittest.main()
