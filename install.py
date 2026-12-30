"""Per-user offline installer and uninstaller. No PATH, registry or login changes."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import sys
from zipfile import ZipFile, ZIP_DEFLATED

from cache_sentinel.watch import running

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


def manage(uninstall=False, skill=False, app=APP, target=SKILL):
    manifest = app / "installed.json"
    files = {"program": app / "sentinel.pyz", "launcher": app / "cache-sentinel.cmd", "skill": target}
    known = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    if uninstall and not known:
        raise ValueError("No installation found.")
    if app.exists() and running(app / "data"):
        raise ValueError("Stop Cache Sentinel first.")
    content = {}
    if not uninstall:
        content["program"] = bundle()
        python = sys.executable.replace("%", "%%")
        content["launcher"] = f'@echo off\r\n"{python}" -I "%~dp0sentinel.pyz" --state "%~dp0data" %*\r\n'.encode()
        if skill:
            content["skill"] = (ROOT / "skills/cache-sentinel/SKILL.md").read_bytes()
    for key in known if uninstall else content:
        path = files[key]
        if path.is_symlink() or (path.exists() and checksum(path.read_bytes()) != known.get(key)):
            raise ValueError(f"Refusing to overwrite or remove an unmanaged or modified file: {path}")
    if uninstall:
        for key in known:
            files[key].unlink(missing_ok=True)
        manifest.unlink()
        if "skill" in known and target.parent.is_dir() and not any(target.parent.iterdir()):
            target.parent.rmdir()
        print("Uninstalled. Private snapshots retained in", app / "data")
    else:
        for key, data in content.items():
            path = files[key]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            known[key] = checksum(data)
        manifest.write_text(json.dumps(known), encoding="utf-8")
        print("Installed", files["launcher"])
        if "skill" in known:
            print("Skill", target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--skill", action="store_true")
    group.add_argument("--uninstall", action="store_true")
    try:
        manage(**vars(parser.parse_args()))
    except (ValueError, KeyError, OSError) as exc:
        parser.error(str(exc))
