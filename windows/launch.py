"""Started with the private, isolated CPython distribution."""
import sys
sys.dont_write_bytecode = True

import configparser
import ctypes
import json
import hashlib
import time
from pathlib import Path
from cache_sentinel.__main__ import HOME, STATE, main, running
from cache_sentinel.watch import atomic_write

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


def migrate(startup, rollback=False):
    """Bridge the verified Python launcher. Keep its original manifest for rollback."""
    legacy = STATE.parent
    manifest = legacy / "installed.json"
    if not manifest.is_file() or manifest.is_symlink():
        return
    known = json.loads(manifest.read_bytes())
    command = legacy / "cache-sentinel.cmd"
    old_link = startup / "Cache Sentinel.lnk"
    saved_link = legacy / "startup-before-desktop.lnk"
    backup = legacy / "launcher-before-desktop.bak"
    folder = Path(sys.executable).parent
    # Relative paths work with Unicode profiles and virtualized LOCALAPPDATA.
    if folder == legacy.parent / "Programs" / "Cache Sentinel":
        path = r"%~dp0..\Programs\Cache Sentinel"
    else:
        path = str(folder).replace("%", "%%")
    bridge = (f'@echo off\r\n"{path}\\cache-sentinel.exe" -I "{path}\\launch.py" '
              '--state "%~dp0data" %*\r\n').encode("mbcs", errors="strict")

    def owned(file, key):
        return (file.is_file() and not file.is_symlink()
                and hashlib.sha256(file.read_bytes()).hexdigest() == known.get(key))

    if rollback:
        if owned(backup, "launcher") and command.is_file() and not command.is_symlink() and command.read_bytes() == bridge:
            atomic_write(command, backup.read_bytes())
        if owned(saved_link, "startup") and not old_link.exists():
            saved_link.rename(old_link)
        return
    if not owned(legacy / "sentinel.pyz", "program") or not command.is_file() or command.is_symlink():
        return
    if owned(old_link, "startup") and saved_link.exists():
        raise ValueError("A shortcut backup already exists. Review the legacy installation.")
    if owned(command, "launcher"):
        if not backup.exists():
            atomic_write(backup, command.read_bytes())
        if not owned(backup, "launcher"):
            raise ValueError("Existing launcher backup differs. Review the legacy installation.")
        atomic_write(command, bridge)
    if not owned(backup, "launcher") or command.read_bytes() != bridge:
        return
    if owned(old_link, "startup"):
        old_link.rename(saved_link)
    if running(STATE) and not running(folder):
        sys.argv[1:] = ["stop"]
        if main():
            raise ValueError("Unable to stop the previous monitor.")
        sys.argv[1:] = ["start", *watch_args()[1:]]
        if main():
            raise ValueError("Unable to start the desktop monitor.")


def stop_desktop():
    folder = Path(sys.executable).parent
    if not running(folder):
        return 0
    sys.argv[1:] = ["stop"]
    result = main()
    for _ in range(50):
        if not running(folder):
            return result or 0
        time.sleep(.1)
    return 1


if len(action) == 2 and action[0] in ("migrate", "restore"):
    migrate(Path(action[1]), action[0] == "restore")
    sys.exit(0)
if action == ["open"]:
    if running(STATE):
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
elif action in (["stop-installed"], ["stop-menu"]):
    result = stop_desktop()
    if action == ["stop-menu"]:
        if result or running(STATE):
            text = ("El monitor sigue activo. Revisá el estado." if es else "The watcher is still running. Check status.")
        else:
            text = ("Monitor detenido." if es else "Monitor stopped.")
        ctypes.windll.user32.MessageBoxW(None, text, "Cache Sentinel", 48 if result else 64)
    sys.exit(result)
sys.exit(main())
