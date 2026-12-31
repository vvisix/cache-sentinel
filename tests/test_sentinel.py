import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cache_sentinel import VERSION
from cache_sentinel.assist import assist
from cache_sentinel.__main__ import main
from cache_sentinel.pricing import estimate
from cache_sentinel.reader import Reader, timestamp, utc
from cache_sentinel.report import analyze
from cache_sentinel.watch import atomic_write, dispatch, lock, running, save
from install import manage

NOW = 1_800_000_000
SID = "00000000-1234-1234-1234-123456789abc"
MODEL = "gpt-6.3-astra"


def row(kind, payload, t=0):
    return (json.dumps(dict(timestamp=utc(NOW+t), type=kind, payload=payload))+"\n").encode()


def record(n, cached=9500, size=10000, model=MODEL, t=None):
    return row("token_usage_record", dict(response_id=str(n), model=model, thread_id=SID,
               usage=dict(input_tokens=size, cached_input_tokens=cached,
                          output_tokens=100, reasoning_output_tokens=30)), n if t is None else t)


def legacy(total, last=None, t=0):
    return row("event_msg", dict(type="token_count", info=dict(
        total_token_usage=dict(input_tokens=total, cached_input_tokens=total//2),
        last_token_usage=last)), t)


class Sentinel(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root / "sessions" / "one.jsonl"
        self.path.parent.mkdir()
        self.meta = row("session_meta", dict(id=SID, instructions="PRIVATE MESSAGE"))
        self.path.write_bytes(self.meta)
        self.reader = Reader(self.root)

    def load(self, *lines, **opts):
        with self.path.open("ab") as stream:
            stream.writelines(lines)
        self.reader.poll()
        return analyze(self.reader, **opts)

    def baseline(self):
        return record(1)+record(2)+record(3)

    def test_incremental_partial_malformed_duplicate_private(self):
        self.load(b"not json\n", row("response_item", dict(content="PRIVATE MESSAGE")),
                  record(0)[:-2])
        self.assertEqual(self.reader.samples(), [])
        r = self.load(record(0)[-2:], record(0), record(2, 20000), events=True)
        self.assertEqual(r["totals"]["requests"], 1)
        self.assertEqual(r["malformed"], 2)
        self.assertEqual(self.reader.poll(), 0)
        self.assertNotIn("PRIVATE", json.dumps(r))
        self.assertNotIn(SID, json.dumps(r))
        self.path.write_bytes(self.meta+record(3, 500))
        self.assertEqual(self.load()["totals"]["cached"], 500)

    def test_mirrors_and_archive(self):
        mirror = legacy(10000, dict(input_tokens=10000))
        self.load(mirror)
        r = self.load(record(1), mirror)
        self.assertEqual(r["sources"], {"record": 1})
        archive = self.root / "archived_sessions"
        archive.mkdir()
        (archive / "two.jsonl").write_bytes(self.path.read_bytes())
        self.assertEqual(self.load()["totals"]["requests"], 1)

    def test_total_only_delta_and_unknown(self):
        r = self.load(legacy(20), legacy(20), legacy(120), legacy(120),
                      legacy(160, dict(input_tokens=40), 4))
        self.assertEqual(r["totals"]["input"], 140)
        self.assertEqual(r["totals"]["unknown_cache_input"], 40)
        self.assertEqual(r["totals"]["hit_ratio"], .5)
        self.assertIsNone(r["totals"]["output"])

    def test_session_isolation(self):
        (self.path.parent / "two.jsonl").write_bytes(
            row("session_meta", dict(id="second", source={"subagent": {}})) +
            legacy(999, dict(input_tokens=999, cached_input_tokens=0)))
        r = self.load(self.baseline(), record(4, 0))
        self.assertEqual(len(r["sessions"]), 2)
        self.assertEqual(len(r["incidents"]), 1)

    def test_prefix_growth_and_boundaries(self):
        r = self.load(self.baseline(), record(4, 9600, 30000), row("compacted", {}),
                      record(5, 0), record(6, 0, model="different"))
        self.assertEqual(r["incidents"], [])
        self.assertEqual(r["categories"]["growth"]["requests"], 1)
        self.assertEqual(r["categories"]["compact"]["requests"], 1)
        self.assertEqual(r["categories"]["model"]["requests"], 1)

    def test_gap_recovery_and_cutoff(self):
        r = self.load(self.baseline(), record(4, 0, t=5000), record(5, t=5010), record(6, t=5020),
                      since=NOW+4000, until=NOW+5015)
        self.assertEqual(r["totals"]["requests"], 2)
        self.assertEqual(r["incidents"][0]["reason"], "gap")
        self.assertEqual(r["verification"], {"pending": 1})
        i = self.load()["incidents"][0]
        self.assertEqual(i["status"], "observed")
        self.assertEqual([c["cached"] for c in i["checks"]], [9500, 9500])

    def test_no_recovery_and_silent_monitor(self):
        r = self.load(self.baseline(), record(4, 0), record(5), record(6, 5000), record(7))
        self.assertEqual(r["incidents"][0]["status"], "not_observed")
        self.assertFalse(self.load(monitor=True)["incidents"])

    def test_pricing_threshold_and_missing(self):
        self.load(record(1, 100, 272000), record(2, 100, 272001), record(3, model="unknown"))
        a, b, c = self.reader.samples()
        self.assertAlmostEqual(estimate(a), (271900*8+40+4000)/1e6)
        self.assertAlmostEqual(estimate(b), (271901*16+80+6000)/1e6)
        self.assertIsNone(estimate(c))
        a.writes = 1
        self.assertIsNone(estimate(a))

    @patch("cache_sentinel.watch.notify", return_value="submitted")
    def test_alerts(self, notify):
        ledger = {}
        r = self.load(self.baseline())
        dispatch(r, ledger, NOW, NOW+1503, 1500, "monitor")
        notify.assert_not_called()
        for _ in range(2):
            dispatch(r, ledger, NOW, NOW+1503, 1500, "advisor")
        self.assertEqual(notify.call_count, 1)
        r = self.load(record(4, 0, t=1600))
        dispatch(r, ledger, NOW+1601, NOW+1601, 1500, "advisor")
        self.assertEqual(notify.call_count, 1)
        for _ in range(2):
            dispatch(r, ledger, NOW, NOW+1601, 1500, "assisted")
        self.assertIn("assist", notify.call_args.args[0])
        r = self.load(record(5, t=1610), record(6, t=1620))
        dispatch(r, ledger, NOW, NOW+1621, 1500, "advisor")
        self.assertEqual(notify.call_count, 3)

    @patch("cache_sentinel.assist.subprocess.run")
    @patch("cache_sentinel.assist.shutil.which", return_value="trusted/codex.exe")
    @patch("sys.stdin.isatty", return_value=True)
    def test_consent(self, tty, which, run):
        r = self.load(self.baseline(), record(4, 0))
        key = r["incidents"][0]["id"]
        with patch("builtins.input", return_value="y"):
            assist(r, self.reader, key)
        run.assert_not_called()
        with patch("builtins.input", return_value="RESUME "+key):
            assist(r, self.reader, key)
        run.assert_called_once_with(["trusted/codex.exe", "resume", SID, "--model", MODEL], check=True,
                                    env=dict(os.environ, CODEX_HOME=str(self.root.resolve())))

    def test_archive_legacy_mirror_and_historical_cutoff(self):
        archive = self.root / "archived_sessions"
        archive.mkdir()
        mirror = legacy(10000, dict(input_tokens=10000, cached_input_tokens=9500))
        (archive / "old.jsonl").write_bytes(self.meta + mirror)
        self.assertEqual(self.load(mirror, record(1))["sources"], {"record": 1})
        self.assertEqual(self.load(until=NOW)["sources"], {"legacy": 1})
        self.assertEqual(self.load(record(1, t=200))["totals"]["requests"], 1)

    def test_legacy_snapshots_and_counter_reset(self):
        last = dict(input_tokens=500, cached_input_tokens=200)
        def snapshot(t):
            return row("event_msg", dict(type="token_count", info={"last_token_usage": last}), t)
        r = self.load(snapshot(1), snapshot(2), legacy(5000), legacy(100), legacy(200))
        self.assertEqual(r["totals"]["requests"], 2)
        self.assertEqual(r["totals"]["input"], 600)

    def test_record_without_id_wins_over_identical_snapshot(self):
        data = dict(input_tokens=1000, cached_input_tokens=900)
        mirror = row("event_msg", dict(type="token_count", info=dict(last_token_usage=data)))
        r = self.load(mirror, row("token_usage_record", dict(usage=data)))
        self.assertEqual(r["sources"], {"record": 1})

    def test_fork_and_foreign_usage(self):
        other = row("session_meta", dict(id="other"))
        report = self.load(self.baseline(), other, record(4, 0))
        self.assertEqual(report["totals"]["requests"], 0)

    def test_no_false_recovery_at_requested_cutoff(self):
        r = self.load(self.baseline(), record(4, 0), record(5, 8500), record(6, 8500),
                      until=NOW+5)
        self.assertEqual(r["verification"], {"pending": 1})
        self.assertEqual(self.load()["verification"], {"observed": 1})

    def test_mixed_coverage_and_weighting(self):
        unknown = row("token_usage_record", dict(usage=dict(input_tokens=700)), 3)
        t = self.load(record(1, 900, 1000), record(2, 0, 9000), unknown)["totals"]
        self.assertEqual((t["input"], t["unknown_cache_input"]), (10700, 700))
        self.assertAlmostEqual(t["hit_ratio"], .09)
        self.assertEqual((t["cached"], t["uncached"]), (900, 9100))
        self.assertEqual((t["output"], t["reasoning"], t["unpriced_requests"]), (200, 60, 1))

    def test_oversized_compaction_partial_and_privacy(self):
        line = json.dumps(dict(timestamp=utc(NOW+4), ordinal=9, type="compacted",
                               payload={"body": "x"*1100000}), separators=(",", ":")).encode()
        self.load(self.baseline(), line)
        r = self.load(b"\n", record(5, 0), record(6, model="PRIVATE"), events=True)
        self.assertEqual(r["malformed"], 0)
        self.assertNotIn("PRIVATE", json.dumps(r))
        self.assertEqual(r["events"][3]["classification"], "compact")
        self.assertFalse(r["incidents"])

    def test_invalid_and_fractional_timestamps(self):
        self.assertEqual(timestamp("2026-01-01T00:00:00.1Z"), timestamp("2026-01-01T01:00:00.100+01:00"))
        with self.assertRaises(ValueError):
            timestamp("2026-01-01T00:00:00")
        r = self.load(row("token_usage_record", dict(usage=dict(input_tokens=100,
                      reasoning_output_tokens=20, output_tokens=10))))
        self.assertEqual(r["malformed"], 1)

    def test_boundaries_and_interrupted_recovery(self):
        r = self.load(self.baseline(), record(4, 6500), row("compacted", {}), record(5, 0))
        self.assertEqual(r["verification"], {"inconclusive": 1})
        self.assertEqual(r["categories"]["compact"]["requests"], 1)

    @patch("install.shortcut", return_value=b"L\0\0\0synthetic")
    def test_windows_startup(self, shortcut):
        app, link = self.root / "test app", self.root / "Startup" / "Cache Sentinel.lnk"
        options = dict(app=app, startup=link)
        manage(**options)
        shortcut.assert_not_called()
        self.assertFalse(link.exists())
        manage(**options, autostart="on")
        shortcut.assert_called_once_with(app)
        self.assertEqual(link.read_bytes()[:4], b"L\0\0\0")
        manage(**options, autostart="status")
        manage(**options, autostart="off")
        self.assertFalse(link.exists())
        manage(**options, autostart="on")
        original = link.read_bytes()
        link.write_bytes(b"user edits")
        with self.assertRaises(ValueError):
            manage(**options, uninstall=True)
        self.assertTrue((app / "sentinel.pyz").exists())
        link.write_bytes(original)
        manage(**options, uninstall=True)
        self.assertFalse(link.exists())

    def test_shortcut_errors_preserve_installation(self):
        app, link = self.root / "app", self.root / "Startup/test.lnk"
        with patch("install.shortcut", return_value=b"original"):
            manage(app=app, startup=link, autostart="on")
        files = [app/"installed.json", app/"sentinel.pyz", app/"cache-sentinel.cmd", link]
        before = [p.read_bytes() for p in files]
        for error, message in (
            (subprocess.TimeoutExpired("ps", 45, stderr=b"shell\ncreate\nsave\n"), "timed out after 45s during save"),
            (subprocess.CalledProcessError(1, "ps", stderr=b"shell\n"), "failed during shell"),
            (FileNotFoundError(), "failed during launch"),
        ):
            with self.subTest(message=message), patch.dict(os.environ, SystemRoot="Windows"), \
                    patch("install.Path.is_file", return_value=True), \
                    patch("install.subprocess.run", side_effect=error) as invoke, \
                    self.assertRaisesRegex(ValueError, message):
                manage(app=app, startup=link, autostart="on")
            self.assertEqual(invoke.call_args.kwargs["timeout"], 45)
            self.assertIn("-STA", invoke.call_args.args[0])
            self.assertEqual([p.read_bytes() for p in files], before)

    def test_invalid_manifest(self):
        (self.root / "installed.json").write_text("[]")
        with self.assertRaises(ValueError):
            manage(app=self.root)

    def test_failed_install_rolls_back(self):
        app = self.root / "test app"
        def write(path, data):
            if path.name == "installed.json":
                raise PermissionError()
            atomic_write(path, data)
        with patch("install.atomic_write", side_effect=write), self.assertRaises(PermissionError):
            manage(app=app)
        self.assertFalse((app / "sentinel.pyz").exists())
        self.assertFalse((app / "cache-sentinel.cmd").exists())

    def cli(self, *args, error=False):
        argv = ["cache-sentinel", "--home", str(self.root), "--state", str(self.root / "data"), *args]
        with patch.object(sys, "argv", argv), patch("sys.stdout", new_callable=io.StringIO) as out, \
                patch("sys.stderr", new_callable=io.StringIO) as err:
            self.assertEqual(main(), 1 if error else None, err.getvalue())
            return err.getvalue() if error else out.getvalue()

    def test_cli_dates_and_session_boundary(self):
        self.load(self.baseline(), record(4, 0), row("session_meta", dict(id="future"), 5))
        result = self.cli("analyze", "--until", utc(NOW+4), "--since", utc(NOW+4), "--json", "--events")
        report = json.loads(result)
        self.assertEqual(report["totals"]["requests"], 1)
        self.assertEqual(report["events"][0]["classification"], "drop")
        self.assertIn("pending", self.cli("analyze", "--until", utc(NOW+4), "--sessions"))

    def test_cli_watch_status_and_stop(self):
        state = self.root / "data"
        self.assertIn("No monitor", self.cli("status", error=True))
        self.load(self.baseline(), record(4, 0))
        state.mkdir()
        save(state / "status.json", {"alerts": [None]})
        def next_poll(seconds):
            self.assertTrue(running(state))
            snapshot = json.loads(self.cli("status", "--json"))
            self.assertEqual(snapshot["watcher_pid"], os.getpid())
            self.assertEqual(snapshot["watcher_version"], VERSION)
            self.assertIn("Already running", self.cli("start", error=True))
            (state / "stop").touch()
        with patch("cache_sentinel.watch.time.sleep", side_effect=next_poll), \
                patch("cache_sentinel.watch.notify") as notify:
            self.cli("watch", "--mode", "monitor")
            notify.assert_not_called()
        self.assertIn("Stopped", self.cli("status"))
        self.assertFalse(json.loads(self.cli("status", "--json"))["running"])
        self.assertIn("Stopped", self.cli("stop"))
        self.assertIn("assisted mode", self.cli("assist", "test", error=True))

    def test_agent_alerts_and_unknown_cache(self):
        self.path.write_bytes(row("session_meta", dict(id=SID, source={"subagent": {}})))
        report = self.load(self.baseline(), record(4, 0))
        with patch("cache_sentinel.watch.notify") as notify:
            dispatch(report, {}, NOW, NOW+5, 1500, "advisor")
            notify.assert_not_called()
        r = self.load(record(5, cached=None), record(6, 0))
        self.assertEqual(r["verification"], {"inconclusive": 1})

    def test_assist_refuses_current_directory(self):
        r = self.load(self.baseline(), record(4, 0))
        with patch("cache_sentinel.assist.shutil.which", return_value=str(Path.cwd()/"codex.exe")), \
                patch("sys.stdin.isatty", return_value=True), self.assertRaises(ValueError):
            assist(r, self.reader, r["incidents"][0]["id"])

    def test_single_watcher(self):
        state = self.root / "data"
        with lock(state):
            self.assertTrue(running(state))
        self.assertFalse(running(state))

    def test_windows_busy_snapshot(self):
        import os
        real = os.replace
        path = self.root / "status.json"
        save(path, {"version": 1})
        def replace(src, dest):
            if busy.pop():
                raise PermissionError()
            real(src, dest)
        busy = [False, True]
        with patch("cache_sentinel.watch.os.replace", side_effect=replace):
            save(path, {"version": 2})
        self.assertEqual(json.loads(path.read_text()), {"version": 2})

    def test_install_uninstall(self):
        app, skill = self.root / "test app", self.root / "skill" / "SKILL.md"
        manage(skill=True, app=app, target=skill)
        self.assertTrue(skill.exists())
        result = subprocess.check_output([sys.executable, "-I", app/"sentinel.pyz", "--home", self.root,
                                          "analyze", "--json"])
        self.assertEqual(json.loads(result)["files"], 1)
        data = skill.read_bytes()
        skill.write_bytes(b"user edits")
        with self.assertRaises(ValueError):
            manage(uninstall=True, app=app, target=skill)
        self.assertTrue((app/"sentinel.pyz").exists())
        skill.write_bytes(data)
        manage(uninstall=True, app=app, target=skill)
        self.assertFalse(skill.exists())
        self.assertFalse((app/"sentinel.pyz").exists())
