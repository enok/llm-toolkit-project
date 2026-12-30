"""Tests for `kb.py backup` and its scheduler entry: docker is faked, nothing real is stopped or copied."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from datetime import timedelta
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
        if cmd[:2] == ["docker", "info"] or cmd[:3] in (["docker", "image", "inspect"],
                                                        ["docker", "volume", "inspect"]):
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
        self.dest = self.tmp / "drive" / "kb-backups" / "acme"
        self.dest.mkdir(parents=True)
        self.staging = self.tmp / "staging"
        (self.tmp / "kb.env").write_text(
            f"LLM_KB_BACKUP_DIR={self.dest}\nLLM_KB_BACKUP_NAME=acme\nLLM_KB_BACKUP_STAGING={self.staging}\n",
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
        self.assertTrue(archive.startswith("acme-"))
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

    def old_backups(self, *bases):
        for base in bases:
            for suffix in (".tar.gz", ".tar.gz.sha256", ".manifest.json"):
                (self.dest / (base + suffix)).write_text("{}", encoding="utf-8")

    def keep(self, value):
        with (self.tmp / "kb.env").open("a", encoding="utf-8") as fh:
            fh.write(f"LLM_KB_BACKUP_KEEP={value}\n")

    def bases(self):
        return {p.name.split(".")[0] for p in self.dest.iterdir()}

    def test_keep_deletes_only_the_oldest_backups_of_this_name(self):
        old = [f"acme-2020010{d}T000000Z" for d in (1, 2, 3, 4, 5)]
        others = {"acme-web-20200101T000000Z", "other-20200101T000000Z"}
        self.old_backups(*old, *others)
        (self.dest / "acme-20190101T000000Z.tar.gz").write_text("no manifest", encoding="utf-8")
        (self.dest / f"{old[0]}.tar.gz").unlink()  # an earlier prune was cut off here
        self.keep(2)
        rc, text, _ = self.run_backup(FakeDocker(self.staging))
        self.assertEqual(rc, 0, text)
        left = self.bases()
        self.assertTrue(left >= others | {old[4], "acme-20190101T000000Z"})
        self.assertFalse(left & set(old[:4]))
        self.assertEqual(len(kb.manifests(self.dest, "acme")), 2)  # the new one and old[4]
        self.assertIn("2 backup(s) in", text)
        log = (self.data / "state" / "backup.log").read_text(encoding="utf-8")
        self.assertIn(f"deleted old backup {old[0]}", log)

    def test_nothing_is_deleted_while_there_are_fewer_backups_than_keep(self):
        old = [f"acme-2020010{d}T000000Z" for d in (1, 2, 3)]
        self.old_backups(*old)
        self.keep(5)
        rc, text, _ = self.run_backup(FakeDocker(self.staging))
        self.assertEqual(rc, 0, text)
        self.assertTrue(self.bases() >= set(old))
        self.assertEqual(len(kb.manifests(self.dest, "acme")), 4)

    def test_a_backup_from_the_same_second_is_not_overwritten(self):
        first = kb.parse_iso("2026-01-01T00:00:00Z")
        clock = [first]
        self.old_backups("acme-20260101T000000Z")
        self.keep(1)

        def sleep(seconds):
            clock[0] += timedelta(seconds=seconds)

        with mock.patch.object(kb, "utcnow", lambda: clock[0]), mock.patch.object(kb.time, "sleep", sleep):
            rc, text, _ = self.run_backup(FakeDocker(self.staging))
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.bases(), {"acme-20260101T000001Z"})

    def test_the_new_backup_survives_sets_dated_in_the_future(self):
        self.old_backups("acme-20990101T000000Z", "acme-20990102T000000Z")
        self.keep(1)
        rc, text, _ = self.run_backup(FakeDocker(self.staging))
        self.assertEqual(rc, 0, text)
        left = self.bases()
        self.assertEqual(len(left), 1)
        self.assertFalse(left & {"acme-20990101T000000Z", "acme-20990102T000000Z"})
        self.assertEqual(len(list(self.dest.iterdir())), 3)

    def test_nothing_is_deleted_without_keep_with_dest_or_after_a_failed_backup(self):
        old = ["acme-20200101T000000Z", "acme-20200102T000000Z"]
        self.old_backups(*old)
        for value, docker, extra, rc_want in ((None, {}, (), 0), (0, {}, (), 0),
                                              (1, {}, ("--dest", str(self.dest)), 0), (1, {"count": 6}, (), 1)):
            with self.subTest(value=value, extra=extra, rc=rc_want):
                if value is not None:
                    self.keep(value)
                rc, text, _ = self.run_backup(FakeDocker(self.staging, **docker), *extra)
                self.assertEqual(rc, rc_want, text)
                self.assertTrue(self.bases() >= set(old))

    def test_a_skipped_backup_deletes_nothing(self):
        old = {"acme-20200101T000000Z", "acme-20200102T000000Z"}
        self.old_backups(*old)
        self.keep(1)
        docker = FakeDocker(self.staging)

        def with_ingest(cmd, **kw):
            if list(cmd)[:2] == ["docker", "ps"]:
                return proc(cmd, stdout="abc123\n")
            return docker(cmd, **kw)

        rc, text, _ = self.run_backup(with_ingest)
        self.assertEqual(rc, kb.EXIT_BUSY, text)
        self.assertEqual(self.bases(), old)

    def test_bad_keep_is_refused_before_anything_runs(self):
        for value in ("-1", "two", "1.5"):
            with self.subTest(value=value):
                self.keep(value)
                docker = FakeDocker(self.staging)
                rc, _, errtext = self.run_backup(docker)
                self.assertNotEqual(rc, 0)
                self.assertIn("LLM_KB_BACKUP_KEEP", errtext)
                self.assertEqual(docker.calls, [])

    def test_a_failed_delete_keeps_the_backup_ok(self):
        self.old_backups("acme-20200101T000000Z")
        self.keep(1)
        with mock.patch.object(kb.Path, "unlink", autospec=True, side_effect=self.refuse_old(kb.Path.unlink)):
            rc, text, _ = self.run_backup(FakeDocker(self.staging))
        self.assertEqual(rc, 0, text)
        self.assertIn("could not delete old backup acme-20200101T000000Z", text)
        self.assertTrue((self.dest / "acme-20200101T000000Z.manifest.json").exists())  # so the next run retries

    def listing(self, *answers):
        """Patch os.listdir for the backup folder only: each answer is an error to raise, a list, or None (real)."""
        real, left = os.listdir, list(answers)

        def fake(path="."):
            if Path(path) != self.dest or not left:
                return real(path)
            answer = left.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return real(path) if answer is None else answer
        return mock.patch.object(kb.os, "listdir", fake)

    def test_a_folder_that_cannot_be_listed_is_an_error_but_the_backup_is_saved(self):
        old = {"acme-20200101T000000Z", "acme-20200102T000000Z"}
        refused = PermissionError("refused")
        denied, missing = "could not list the backup folder: PermissionError", "listing does not show the new backup"
        for answers, why in (((refused, refused), denied), ((refused, None), denied), ((None, refused), denied),
                             (([], []), missing), ((None, []), missing),
                             (([], ["acme-20200101T000000Z.manifest.json"]), missing)):
            with self.subTest(answers=answers):
                for path in self.dest.iterdir():
                    path.unlink()
                self.old_backups(*old)
                self.keep(1)
                with self.listing(*answers):
                    rc, text, _ = self.run_backup(FakeDocker(self.staging))
                self.assertEqual(rc, 1, text)
                self.assertIn(why, text)
                self.assertIn("the new backup was saved, no old backups were deleted", text)
                self.assertNotIn("backup(s) in", text)
                self.assertEqual(len(self.bases() - old), 1)
                self.assertEqual(self.bases() & old, old)
                self.assertIn(why, (self.data / "state" / "backup.log").read_text(encoding="utf-8"))

    @unittest.skipIf(os.name == "nt" or getattr(os, "geteuid", lambda: 0)() == 0, "needs folder permissions to apply")
    def test_a_really_unreadable_folder_is_not_taken_for_an_empty_one(self):
        self.dest.chmod(0o300)
        self.addCleanup(self.dest.chmod, 0o700)
        with self.assertRaises(PermissionError):
            kb.manifests(self.dest, "acme")

    def test_a_missing_folder_has_no_backups(self):
        self.assertEqual(kb.manifests(self.dest / "missing", "acme"), [])
        self.assertEqual(kb.manifests(self.tmp / "kb.env", "acme"), [])  # a file, not a folder

    def test_doctor_reports_a_backup_folder_it_cannot_list(self):
        with mock.patch.object(kb, "run_cmd", lambda cmd, **kw: proc(cmd)), self.listing(PermissionError("refused")):
            rc, text, _ = self.run_main("doctor")
        self.assertEqual(rc, 1, text)
        self.assertRegex(text, r"recent verified backup - could not list the backup folder: PermissionError")

    @staticmethod
    def refuse_old(unlink):
        def fake(path, *args, **kwargs):
            if path.name == "acme-20200101T000000Z.tar.gz":
                raise PermissionError("locked")
            return unlink(path, *args, **kwargs)
        return fake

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

    def test_a_stopped_stack_is_left_stopped(self):
        docker = FakeDocker(self.staging)
        answers = iter([kb.ServiceUnavailable("down"), {"chunks": 7}, {"chunks": 7}])

        def health(cfg, method, path, payload=None, timeout=10):
            value = next(answers)
            if isinstance(value, Exception):
                raise value
            return value

        with mock.patch.object(kb, "run_cmd", docker), mock.patch.object(kb, "http_json", health):
            rc, text, _ = self.run_main("backup")
        self.assertEqual(rc, 0, text)
        self.assertIn("left stopped", text)
        ups = [c for c in docker.calls if c[:2] == ["docker", "compose"] and "up" in c]
        stop = docker.index_of(lambda c: c[:2] == ["docker", "compose"] and "stop" in c)
        self.assertEqual(len(ups), 1)  # started once to read the count, never restarted after the copy
        self.assertLess(docker.calls.index(ups[0]), stop)

    def test_a_stack_started_only_for_the_count_is_stopped_on_skip(self):
        docker = FakeDocker(self.staging)
        original = docker.__call__
        ps_calls = []

        def ingest_appears(cmd, **kw):
            if list(cmd)[:2] == ["docker", "ps"]:
                ps_calls.append(cmd)
                return proc(cmd, stdout="abc\n" if len(ps_calls) > 1 else "")
            return original(cmd, **kw)

        answers = iter([kb.ServiceUnavailable("down"), {"chunks": 7}, {"chunks": 7}])

        def health(cfg, method, path, payload=None, timeout=10):
            value = next(answers)
            if isinstance(value, Exception):
                raise value
            return value

        with mock.patch.object(kb, "run_cmd", ingest_appears), mock.patch.object(kb, "http_json", health):
            rc, text, _ = self.run_main("backup")
        self.assertEqual(rc, kb.EXIT_BUSY)
        self.assertIn("left stopped", text)
        self.assertTrue(any(c[:2] == ["docker", "compose"] and "stop" in c for c in docker.calls))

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


class ProjectBackupTests(KBTestCase):
    """--project: the Chroma volume is mounted read-only on its own path and the project's containers are used."""

    LAYOUT = False

    def setUp(self):
        super().setUp()
        for key in ("LLM_KB_ENV_FILE", "LLM_KB_DATA_DIR", "LLM_KB_CORPUS_DIR"):
            os.environ.pop(key)
        self.make_corpus()
        self.dest = self.tmp / "drive" / "acme"
        self.dest.mkdir(parents=True)
        self.staging = self.tmp / "staging"
        with mock.patch.object(kb, "run_cmd", lambda cmd, **kw: proc(cmd)):
            self.assertEqual(self.run_main("--project", "acme", "init", "--corpus", str(self.corpus),
                                           "--port", "8012")[0], 0)
        envf = self.home / ".llm-toolkit" / "projects" / "acme" / "kb.env"
        envf.write_text(envf.read_text() + f"LLM_KB_BACKUP_DIR={self.dest}\nLLM_KB_BACKUP_STAGING={self.staging}\n")

    def test_project_backup_uses_volume_and_project_containers(self):
        docker = FakeDocker(self.staging)
        with FakeService() as svc:
            envf = self.home / ".llm-toolkit" / "projects" / "acme" / "kb.env"
            envf.write_text(envf.read_text().replace("LLM_KB_PORT=8012", f"LLM_KB_PORT={svc.port}"))
            with mock.patch.object(kb, "run_cmd", docker):
                rc, text, _ = self.run_main("--project", "acme", "backup")
        self.assertEqual(rc, 0, text)
        tar = next(c for c in docker.calls if c[:2] == ["docker", "run"] and kb.TAR_SCRIPT in c)
        self.assertIn("llm-kb-acme-chroma:/chroma:ro", tar)
        self.assertIn("chroma=/chroma", tar)
        self.assertIn("inbox=/src/inbox", tar)
        inspect = next(c for c in docker.calls if c[:2] == ["docker", "inspect"])
        self.assertEqual(inspect[-1], "llm-kb-acme-chroma")
        ps = next(c for c in docker.calls if c[:2] == ["docker", "ps"])
        self.assertIn("label=com.docker.compose.project=llm-kb-acme", ps)
        self.assertEqual(len(list(self.dest.glob("acme-*.manifest.json"))), 1)

    def test_project_backup_schedule_has_its_own_names(self):
        store = {"tab": ""}

        def fake(cmd, **kw):
            if cmd[:2] == ["crontab", "-l"]:
                return proc(cmd, stdout=store["tab"])
            if cmd[:2] == ["crontab", "-"]:
                store["tab"] = kw["input"]
            return proc(cmd)

        with mock.patch.object(kb, "run_cmd", fake), mock.patch.object(kb, "detect_os", return_value="Linux"):
            self.assertEqual(self.run_main("--project", "acme", "schedule", "install", "--job", "backup")[0], 0)
            os.environ.pop("LLM_KB_PROJECT", None)
            (self.tmp / "toolkit.env").write_text(f"LLM_KB_BACKUP_DIR={self.dest}\n")
            os.environ["LLM_KB_ENV_FILE"] = str(self.tmp / "toolkit.env")
            self.assertEqual(self.run_main("schedule", "install", "--job", "backup")[0], 0)
            lines = store["tab"].splitlines()
            self.assertEqual(len(lines), 2)
            self.assertTrue(any(l.endswith("# llm-toolkit-kb-backup:acme") and "--project acme backup" in l
                                for l in lines))
            self.assertEqual(self.run_main("schedule", "remove", "--job", "backup")[0], 0)  # toolkit entry only
            self.assertEqual(store["tab"].splitlines(), [l for l in lines if l.endswith(":acme")])
            rc, _, err = self.run_main("--project", "acme", "schedule", "install")
            self.assertEqual(rc, 2)
            self.assertIn("belongs to the toolkit KB", err)
        csv = '"\\llm-toolkit-kb-backup.foo","x"\n"\\llm-toolkit-kb-backup.foo-bar","x"\n"\\llm-toolkit-kb-sync-08","x"\n'
        self.assertEqual(kb.parse_win_tasks(csv, "llm-toolkit-kb-backup.foo"), ["llm-toolkit-kb-backup.foo"])
        self.assertEqual(kb.parse_win_tasks(csv), ["llm-toolkit-kb-sync-08"])
        self.assertEqual(kb.parse_win_tasks('"\\llm-toolkit-kb-backup.foo-12","x"\n', "llm-toolkit-kb-backup.foo"), [])
        task = kb.make_schtasks_args("2", "0-6", ["x"], task="llm-toolkit-kb-backup.acme")[0]
        self.assertEqual(kb.parse_win_tasks('"\\llm-toolkit-kb-backup.acme","x"\n'), [])
        self.assertEqual(kb.parse_win_tasks('"\\llm-toolkit-kb-backup.acme","x"\n', kb.BACKUP_WIN_TASK), [])
        self.assertEqual(task[task.index("/TN") + 1], "llm-toolkit-kb-backup.acme")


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
