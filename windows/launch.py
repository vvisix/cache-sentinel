"""Started with the private, isolated CPython distribution."""
import sys
sys.dont_write_bytecode = True

import configparser
import ctypes
import json
from pathlib import Path
from cache_sentinel.__main__ import HOME, STATE, main, running

cfg = configparser.ConfigParser()
cfg.read(Path(__file__).with_name("preferences.ini"), encoding="utf-8-sig")
sys.sentinel_desktop = True
sys.sentinel_notifications = cfg.getboolean("monitor", "notifications", fallback=True)
action = sys.argv[1:]
es = cfg.get("monitor", "language", fallback="en") == "es"


def watch_args():
    # Preserve the last local monitor policy, including a deliberately silent mode.
    try:
        report = json.loads((STATE / "status.json").read_bytes())
        mode, minutes = report.get("mode"), report.get("idle_minutes")
        if mode in ("monitor", "advisor", "assisted") and type(minutes) is int and 1 <= minutes <= 1440:
            return ["watch", "--mode", mode, "--idle-minutes", str(minutes)]
    except (OSError, ValueError, AttributeError):
        pass
    return ["watch"]


if action == ["open"]:
    if running(STATE):
        if not running(Path(sys.executable).parent):
            text = ("Ya se está ejecutando otro monitor de Cache Sentinel. Detenelo antes de abrir esta versión."
                    if es else "Another Cache Sentinel monitor is running. Stop it before starting this version.")
            ctypes.windll.user32.MessageBoxW(None, text, "Cache Sentinel", 64)
        sys.exit(0)
    if not any((HOME / folder).is_dir() for folder in ("sessions", "archived_sessions")):
        message = ("El monitor está esperando los primeros registros locales de Codex."
                   if es else "The monitor is waiting for the first local Codex session files.")
        ctypes.windll.user32.MessageBoxW(None, message, "Cache Sentinel", 64)
    sys.argv[1:] = watch_args()
elif action == ["login"]:
    if running(STATE):
        sys.exit(0)
    sys.argv[1:] = watch_args()
elif action == ["stop-installed"]:
    if not running(Path(sys.executable).parent):
        sys.exit(0)
    sys.argv[1:] = ["stop"]
sys.exit(main())
