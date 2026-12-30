import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cache_sentinel.assist import assist
from cache_sentinel.pricing import estimate
from cache_sentinel.reader import Reader, utc
from cache_sentinel.report import analyze
from cache_sentinel.watch import dispatch, lock, running, save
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
        self.assertEqual(r["incidents"][0]["reason"], "growth")
        self.assertEqual(r["incidents"][0]["status"], "inconclusive")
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
    @patch("cache_sentinel.assist.shutil.which", return_value="codex.exe")
    @patch("sys.stdin.isatty", return_value=True)
    def test_consent(self, tty, which, run):
        r = self.load(self.baseline(), record(4, 0))
        key = r["incidents"][0]["id"]
        with patch("builtins.input", return_value="y"):
            assist(r, self.reader, key)
        run.assert_not_called()
        with patch("builtins.input", return_value="RESUME "+key):
            assist(r, self.reader, key)
        run.assert_called_once_with(["codex.exe", "resume", SID, "--model", MODEL], check=True)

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
