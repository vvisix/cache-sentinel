"""Per-user installer. Windows startup is opt-in and uses a per-user shortcut."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

from cache_sentinel.watch import atomic_write, running

ROOT = Path(__file__).resolve().parent
APP = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local/share")) / "CacheSentinel"
SKILL = Path.home() / ".agents/skills/cache-sentinel/SKILL.md"


def bundle():
    data = io.BytesIO()
    with ZipFile(data, "w", compression=ZIP_DEFLATED) as archive:
        for name in ("__init__", "__main__", "reader", "report", "pricing", "advisor", "watch", "assist"):
            path = f"cache_sentinel/{name}.py"
            archive.write(ROOT / path, path)
        archive.writestr("__main__.py", "from cache_sentinel.__main__ import main\nraise SystemExit(main())\n")
    return data.getvalue()


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def startup_path():
    if os.name != "nt":
        raise ValueError("Automatic startup requires Windows.")
    import ctypes
    folder = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 7, None, 0, folder) or not folder.value:
        raise ValueError("Cannot locate the current user's Startup folder.")
    return Path(folder.value) / "Cache Sentinel.lnk"


SHORTCUT_TIMEOUT = 45


def shortcut(app):
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    if not pythonw.is_file():
        raise ValueError("Windows startup requires pythonw.exe next to Python.")
    ps = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    with tempfile.TemporaryDirectory() as folder:
        link = Path(folder) / "Cache Sentinel.lnk"
        script = r"""
$ErrorActionPreference = 'Stop'
[Console]::Error.WriteLine('shell')
$shell = New-Object -ComObject WScript.Shell
[Console]::Error.WriteLine('create')
$link = $shell.CreateShortcut($env:CS_LINK)
$link.TargetPath = $env:CS_PYTHON
$link.Arguments = '-I "' + $env:CS_ROOT + '\sentinel.pyz" --state "' + $env:CS_ROOT + '\data" watch --mode advisor'
$link.WorkingDirectory = $env:CS_ROOT
[Console]::Error.WriteLine('save')
$link.Save()
[Console]::Error.WriteLine('verify')
$saved = $shell.CreateShortcut($env:CS_LINK)
if ($saved.TargetPath -ne $env:CS_PYTHON -or $saved.Arguments -ne $link.Arguments -or
    $saved.WorkingDirectory -ne $env:CS_ROOT) { throw 'Shortcut verification failed' }
"""
        try:
            subprocess.run([str(ps), "-NoLogo", "-NoProfile", "-NonInteractive", "-STA", "-Command", script],
                           env=dict(os.environ, CS_LINK=str(link), CS_PYTHON=str(pythonw),
                                    CS_ROOT=str(app.resolve())), capture_output=True,
                           check=True, timeout=SHORTCUT_TIMEOUT)
            data = link.read_bytes()
        except (subprocess.SubprocessError, OSError) as exc:
            stage = "launch"
            for line in (getattr(exc, "stderr", None) or b"").splitlines():
                if line in (b"shell", b"create", b"save", b"verify"):
                    stage = line.decode("ascii")
            reason = (f"timed out after {SHORTCUT_TIMEOUT}s" if isinstance(exc, subprocess.TimeoutExpired)
                      else "failed")
            raise ValueError(f"Windows shortcut {reason} during {stage}. Retry or install without startup.") from exc
        if not data.startswith(b"L\0\0\0"):
            raise ValueError("Windows returned an invalid shortcut.")
        return data


def manage(uninstall=False, skill=False, app=APP, target=SKILL, autostart=None, startup=None):
    manifest = app / "installed.json"
    files = {"program": app / "sentinel.pyz", "launcher": app / "cache-sentinel.cmd", "skill": target}
    if manifest.is_symlink() or app.is_symlink():
        raise ValueError("Refusing a linked installation or manifest.")
    known = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    if not isinstance(known, dict) or known.keys() - (files.keys() | {"startup"}) or (
            manifest.exists() and not {"program", "launcher"} <= known.keys()):
        raise ValueError("Invalid installation manifest.")
    if autostart or "startup" in known:
        files["startup"] = startup or startup_path()
    if autostart == "status":
        link = files["startup"]
        if link.is_symlink() or (link.exists() and checksum(link.read_bytes()) != known.get("startup")):
            raise ValueError("Unmanaged or modified startup shortcut.")
        print("Startup shortcut:", "on" if link.is_file() else "off")
        return
    if uninstall and not known:
        raise ValueError("No installation found.")
    if app.exists() and running(app / "data"):
        raise ValueError("Stop Cache Sentinel first.")
    content = {}
    remove = set(known) if uninstall else set()
    if not uninstall:
        content["program"] = bundle()
        python = sys.executable.replace("%", "%%")
        content["launcher"] = f'@echo off\r\n"{python}" -I "%~dp0sentinel.pyz" --state "%~dp0data" %*\r\n'.encode()
        if skill:
            content["skill"] = (ROOT / "skills/cache-sentinel/SKILL.md").read_bytes()
        if autostart == "off":
            if "startup" in known:
                remove.add("startup")
            elif files["startup"].exists():
                raise ValueError("Unmanaged startup shortcut.")
        elif autostart == "on" or "startup" in known:
            content["startup"] = shortcut(app)
    changes = {}
    for key in remove | content.keys():
        path = files[key]
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError(f"Refusing a linked file or parent: {path}")
        previous = path.read_bytes() if path.exists() else None
        if previous is not None and checksum(previous) != known.get(key):
            raise ValueError(f"Refusing to overwrite or remove an unmanaged or modified file: {path}")
        if previous != content.get(key):
            changes[path] = (previous, content.get(key))
    updated = {key: value for key, value in known.items() if key not in remove}
    updated.update({key: checksum(data) for key, data in content.items()})
    completed = []
    try:
        for path, (old, new) in changes.items():
            if new is None:
                path.unlink()
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                atomic_write(path, new)
            completed.append((path, old))
        if uninstall:
            manifest.unlink()
        else:
            atomic_write(manifest, json.dumps(updated).encode())
    except OSError:
        for path, old in reversed(completed):
            if old is None:
                path.unlink(missing_ok=True)
            else:
                atomic_write(path, old)
        raise
    if uninstall:
        print("Uninstalled. Private snapshots retained in", app / "data")
    else:
        print("Installed", files["launcher"])
        if "startup" in files:
            print("Startup shortcut:", "on" if "startup" in updated else "off")
        if "skill" in updated:
            print("Skill", target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skill", action="store_true")
    parser.add_argument("--uninstall", action="store_true")
    parser.add_argument("--autostart", choices=("on", "off", "status"),
                        help="Install with or without a Windows login shortcut, or check it.")
    args = parser.parse_args()
    if (args.uninstall and (args.skill or args.autostart)) or (args.skill and args.autostart == "status"):
        parser.error("Use --uninstall and --autostart status separately.")
    try:
        manage(**vars(args))
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
