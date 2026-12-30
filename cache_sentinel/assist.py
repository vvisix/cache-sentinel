"""The only action that can open Codex. Never invoked by the watcher."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from .pricing import RATES


def assist(report, reader, incident_id):
    incident = next((i for i in report["incidents"] if i["id"] == incident_id), None)
    if not incident:
        raise ValueError("Unknown incident. Check analyze output.")
    print(incident["action"], "Verification:", incident["status"])
    sid = incident["session"]
    tail = next((t for t in reader.tails.values() if t.sid == sid), None)
    if (not tail or not tail.uuid or not tail.samples or tail.agent or incident["status"] not in ("pending", "not_observed")
            or tail.samples[-1].model != incident["model"] or incident["model"] not in RATES
            or any(i["session"] == sid and i["at"] > incident["at"] for i in report["incidents"])):
        print("Manual review only. No eligible current incident to resume.")
        return
    exe = shutil.which("codex.exe" if os.name == "nt" else "codex")
    if not exe or Path(exe).resolve().parent == Path.cwd() or not sys.stdin.isatty():
        raise ValueError("Interactive terminal and Codex CLI required. Nothing changed.")
    args = [exe, "resume", tail.uuid, "--model", incident["model"]]
    print("Only if this thread is idle and closed elsewhere, resume interactively on the same model.")
    print("Codex may update session state. No prompt supplied. Normal usage applies to your next task.")
    print(subprocess.list2cmdline(args))
    expected = "RESUME " + incident_id
    if input(f"Type {expected} to authorize or Enter to cancel: ") == expected:
        subprocess.run(args, check=True, env=dict(os.environ, CODEX_HOME=str(reader.home.resolve())))
    else:
        print("Cancelled. Nothing changed.")
