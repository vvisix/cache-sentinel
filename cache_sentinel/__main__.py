import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from . import VERSION
from .assist import assist
from .reader import Reader, digest, timestamp
from .report import analyze, display
from .watch import notify, running, watch

HOME = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
STATE = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local/state")) / "CacheSentinel" / "data"


def run():
    parser = argparse.ArgumentParser(prog="cache-sentinel", description="Offline Codex cache monitor")
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--home", type=Path, default=HOME, help="Codex home containing sessions/")
    parser.add_argument("--state", type=Path, default=STATE, help="Private monitor data directory")
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd in ("analyze", "status", "start", "watch", "stop", "assist", "test-notification"):
        p = sub.add_parser(cmd)
        if cmd in ("analyze", "status"):
            p.add_argument("--json", action="store_true")
            p.add_argument("--sessions", action="store_true")
        if cmd in ("watch", "start"):
            p.add_argument("--mode", choices=("monitor", "advisor", "assisted"), default="advisor")
        if cmd in ("analyze", "watch", "start"):
            p.add_argument("--idle-minutes", type=int, default=25)
        if cmd == "analyze":
            p.add_argument("--since", type=timestamp, default=0, help="ISO 8601 with timezone")
            p.add_argument("--until", type=timestamp, default=float("inf"))
            p.add_argument("--events", action="store_true", help="Include samples in JSON")
        if cmd == "assist":
            p.add_argument("incident")
    args = parser.parse_args()
    cmd, state, home = args.command, args.state.resolve(), args.home.resolve()
    idle = getattr(args, "idle_minutes", 25) * 60
    if not 60 <= idle <= 86400:
        parser.error("Choose 1 to 1440 idle minutes.")
    snapshot = state / "status.json"
    if cmd == "test-notification":
        result = notify("Notification test. No Codex request was sent.")
        print(result)
        return int(result == "failed")
    if cmd == "stop":
        if running(state):
            (state / "stop").touch()
            for _ in range(200):
                if not running(state):
                    break
                time.sleep(.1)
            else:
                raise ValueError("Timed out waiting for the monitor.")
        print("Stopped.")
        return
    if cmd == "status":
        if not snapshot.exists():
            raise ValueError("No monitor snapshot yet. Use analyze or start.")
        report = json.loads(snapshot.read_text(encoding="utf-8"))
        report["running"] = running(state)
        if not args.json:
            print("Running" if report["running"] else "Stopped", "| snapshot", report["updated"],
                  "| watcher", report.get("watcher_version", "unknown"), "| PID", report.get("watcher_pid", "?"))
            if any(a["delivery"] == "failed" for a in report["alerts"].values()):
                print("Notification failed. Check Windows notification settings.")
    else:
        if not (cmd == "watch" and getattr(sys, "sentinel_desktop", False)) and not any(
                (home / d).is_dir() for d in ("sessions", "archived_sessions")):
            raise ValueError("No Codex session directory. Check --home or CODEX_HOME.")
        if cmd in ("start", "watch"):
            if running(state):
                raise ValueError("Already running. Stop before changing mode.")
            if cmd == "watch":
                return watch(home, state, args.mode, idle)
            entry = ["-I", sys.argv[0]] if sys.argv[0].endswith(".pyz") else ["-m", "cache_sentinel"]
            executable = sys.executable
            if getattr(sys, "sentinel_desktop", False):
                executable = str(Path(sys.executable).with_name("Cache Sentinel.exe"))
                entry = ["-I", str(Path(executable).with_name("launch.py"))]
            before = snapshot.stat().st_mtime_ns if snapshot.exists() else None
            process = subprocess.Popen([executable, *entry, "--home", str(home), "--state", str(state),
                                        "watch", "--mode", args.mode, "--idle-minutes", str(idle//60)],
                                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, start_new_session=os.name != "nt",
                                       creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            for _ in range(300):
                if process.poll() is not None:
                    raise ValueError("Start failed. Run watch in the foreground for diagnostics.")
                if snapshot.exists() and snapshot.stat().st_mtime_ns != before:
                    print(f"Started {args.mode} (PID {process.pid}). Use status or stop.")
                    return
                time.sleep(.1)
            raise ValueError("Still initializing. Check status before restarting.")
        reader = Reader(home, getattr(args, "until", float("inf")))
        reader.poll()
        if cmd == "assist":
            if not running(state) or not snapshot.exists():
                raise ValueError("Start in assisted mode before reviewing actions.")
            live = json.loads(snapshot.read_text(encoding="utf-8"))
            if (live["mode"] != "assisted" or live.get("home_id") != digest(home)
                    or not any(i["id"] == args.incident for i in live["incidents"])):
                raise ValueError("Requires an incident from the running assisted monitor.")
            return assist(analyze(reader, idle=live["idle_minutes"]*60), reader, args.incident)
        if args.since > args.until or (args.events and not args.json):
            parser.error("Check date order. --events requires --json.")
        report = analyze(reader, args.since, args.until, idle, args.events)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        display(report, args.sessions)


def main():
    try:
        return run()
    except (KeyError, TypeError, AttributeError):
        print("Cache Sentinel: invalid monitor snapshot.", file=sys.stderr)
        return 1
    except (ValueError, OSError, subprocess.SubprocessError, EOFError) as exc:
        print(f"Cache Sentinel: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
