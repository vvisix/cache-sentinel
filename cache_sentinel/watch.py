"""Background loop. No Codex process, network access or model calls."""

import json
import os
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager, nullcontext
from pathlib import Path

from . import VERSION
from .reader import Reader, digest, timestamp, utc
from .report import analyze, rate

TOAST = r"""
$ErrorActionPreference = 'Stop'
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType=WindowsRuntime] > $null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType=WindowsRuntime] > $null
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml('<toast><visual><binding template="ToastGeneric"><text>Cache Sentinel</text><text></text></binding></visual></toast>')
$node = $xml.GetElementsByTagName('text').Item(1)
$null = $node.AppendChild($xml.CreateTextNode($env:CACHE_SENTINEL_MESSAGE))
$app = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
$sender = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app)
[Windows.UI.Notifications.NotificationSetting, Windows.UI.Notifications, ContentType=WindowsRuntime] > $null
if ($null -ne $sender.Setting -and $sender.Setting -ne 'Enabled') { throw 'Notifications disabled' }
$sender.Show([Windows.UI.Notifications.ToastNotification]::new($xml))
"""


def notify(message):
    if sys.stdout:
        print(message, flush=True)
    if os.name != "nt":
        return "console"
    if getattr(sys, "sentinel_desktop", False):
        from .desktop import toast
        return toast(message)
    exe = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        subprocess.run([str(exe), "-NoProfile", "-NonInteractive", "-Command", TOAST],
                       env=dict(os.environ, CACHE_SENTINEL_MESSAGE=message), capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW, timeout=12, check=True)
        return "submitted"
    except (OSError, subprocess.SubprocessError):
        return "failed"


def save(path, value):
    atomic_write(path, json.dumps(value).encode())


def atomic_write(path, data):
    stream = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    tmp = Path(stream.name)
    try:
        with stream:
            stream.write(data)
        # Windows readers and antivirus can briefly deny replacement of an open file.
        for attempt in range(6):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt == 5:
                    raise
                time.sleep(.05 * 2**attempt)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


@contextmanager
def lock(state, probe=False):
    if not probe:
        state.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (state / "watch.lock").open("rb" if probe else "a+b") as handle:
        handle.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def running(state):
    try:
        with lock(state, probe=True):
            return False
    except FileNotFoundError:
        return False
    except PermissionError:
        return True
    except BlockingIOError:
        return True


def alerts(report, ledger, started, now, idle, assisted):
    for sid, s in report["sessions"].items():
        if s["agent"]:
            continue
        age = now - timestamp(s["last"])
        if idle <= age < idle + 60 and (s["last_cached"] or 0) >= 2048 and (s["last_ratio"] or 0) >= .70:
            yield sid, "idle", s["last"], (
                f"{sid[:8]}: {idle//60} min idle. Estimated expiry risk only. "
                "Keep related work in this thread. No keep-alive needed.")
    for i in report["incidents"]:
        sid = i["session"]
        if report["sessions"][sid]["agent"] or i["status"] == "ongoing":
            continue
        if i["status"] in ("observed", "not_observed"):
            if (ledger.get(sid + ":drop", {}).get("key") == i["id"]
                    and max(started, now-90) <= timestamp(i["checks"][-1]["at"]) <= now):
                if i["status"] == "observed":
                    yield sid, "recovery", i["id"], (
                        f"{sid[:8]}: reuse observed {rate(i['checks'][-2]['ratio'])}, "
                        f"{rate(i['checks'][-1]['ratio'])} on two later requests.")
                else:
                    yield sid, "unresolved", i["id"], (
                        f"{sid[:8]}: recovery not observed in 3 requests. {i['action']}")
        elif max(started, now-90) <= timestamp(i["at"]) <= now and i["status"] != "inconclusive":
            hint = f" Review: cache-sentinel assist {i['id']}" if assisted else ""
            yield sid, "drop", i["id"], (
                f"{sid[:8]}: cache {rate(i['baseline'])} -> {rate(i['ratio'])}, "
                f"{i['uncached']:,} uncached. {i['action']}{hint}")


def dispatch(report, ledger, started, now, idle, mode):
    if mode == "monitor":
        return
    for sid, kind, key, message in alerts(report, ledger, started, now, idle, mode == "assisted"):
        slot = sid + ":" + kind
        last = ledger.get(slot, {})
        if key == last.get("key") or now - last.get("time", 0) < 900:
            continue
        ledger[slot] = dict(key=key, time=now, delivery=notify(message))


def watch(home, state, mode, idle):
    desktop = getattr(sys, "sentinel_desktop", False)
    owner = lock(Path(sys.executable).parent) if desktop else nullcontext()
    with lock(state), owner:
        stop = state / "stop"
        stop.unlink(missing_ok=True)
        started = time.time()
        reader = Reader(home)
        snapshot = state / "status.json"
        ledger = {}
        if snapshot.exists() and not snapshot.is_symlink():
            try:
                saved = json.loads(snapshot.read_text(encoding="utf-8"))["alerts"]
                ledger = {k: v for k, v in saved.items() if isinstance(v, dict)
                          and isinstance(v.get("time"), (int, float)) and v["time"] <= started
                          and isinstance(v.get("key"), str) and "delivery" in v}
            except (ValueError, KeyError, AttributeError, TypeError, OSError):
                pass
        report = None
        write_errors = 0
        while not stop.exists():
            reader.poll()
            now = time.time()
            if (report is None or reader.changed or len(reader.tails) != report["files"]
                    or reader.errors != report["read_errors"]):
                report = analyze(reader, idle=idle, monitor=mode == "monitor")
            active = [sid for sid, s in report["sessions"].items() if 0 <= now - timestamp(s["last"]) < 300]
            ledger = {k: v for k, v in ledger.items() if now-v["time"] < 86400}
            if getattr(sys, "sentinel_notifications", True):
                dispatch(report, ledger, started, now, idle, mode)
            if (report.get("active") != active or report.get("alerts") != ledger
                    or now - report.get("written", 0) >= 60):
                report.update(active=active, mode=mode, alerts=ledger, started=utc(started),
                              watcher_version=VERSION, watcher_pid=os.getpid(),
                              updated=utc(now), written=now, idle_minutes=idle//60,
                              write_errors=write_errors, home_id=digest(home))
                try:
                    save(snapshot, report)
                except OSError as exc:
                    write_errors += 1
                    report["written"] = 0
                    print("Snapshot write failed, retrying:", exc, file=sys.stderr)
            time.sleep(3)
        stop.unlink(missing_ok=True)
