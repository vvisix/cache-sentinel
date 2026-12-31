"""Exercise only a /DTestBuild binary and a synthetic Codex home on Windows."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import ctypes
import statistics

ROOT = Path(__file__).resolve().parents[1]


def measure(child, seconds=30):
    """Sample the installed process only, using Windows counters."""
    class Memory(ctypes.Structure):
        _fields_ = [("size", ctypes.c_ulong), ("faults", ctypes.c_ulong),
                    ("peak", ctypes.c_size_t), ("resident", ctypes.c_size_t),
                    ("other", ctypes.c_size_t * 6)]

    handle = ctypes.c_void_p(int(child._handle))
    memory = Memory()
    memory.size = ctypes.sizeof(memory)
    def cpu():
        times = [ctypes.c_ulonglong() for _ in range(4)]
        if not ctypes.windll.kernel32.GetProcessTimes(handle, *map(ctypes.byref,times)):
            raise ctypes.WinError()
        return (times[2].value + times[3].value) / 1e7

    samples = []
    start = time.monotonic()
    before = cpu()
    for _ in range(seconds):
        time.sleep(1)
        assert child.poll() is None
        if not ctypes.windll.psapi.GetProcessMemoryInfo(handle,ctypes.byref(memory),memory.size):
            raise ctypes.WinError()
        samples.append(memory.resident / 2**20)
    duration = time.monotonic()-start
    print("Seconds, CPU % one core, mean/peak MiB",round(duration,2),
          round(100*(cpu()-before)/duration,3),round(statistics.mean(samples),2),
          round(memory.peak / 2**20,2),flush=True)


def test():
    with tempfile.TemporaryDirectory(dir=ROOT / ".local",prefix="Desktop test ") as d:
        base = Path(d)
        setup = base/"CacheSentinel-Test.exe"
        shutil.copyfile(ROOT/"dist"/setup.name, setup)
        home = base/"mock-codex"
        app = base/"Sandbox/Program"
        skill = base/"Sandbox/Skill/SKILL.md"
        boot = base/"Sandbox/Startup/Cache Sentinel Monitor.lnk"
        menu = Path(os.environ["APPDATA"])/"Microsoft/Windows/Start Menu/Programs/Cache Sentinel (isolated RC2 test)/Cache Sentinel.lnk"
        state = base/"local/CacheSentinel/data"
        sessions = home/"sessions"
        sessions.mkdir(parents=True)
        fixture = sessions/"test.jsonl"
        env = dict(os.environ, LOCALAPPDATA=str(base/"local"),
                   CODEX_HOME=str(home), PATH=os.environ["SystemRoot"]+r"\System32",
                   PYTHONHOME=str(base/"nonexistent"), PYTHONPATH=str(base/"nonexistent"))
        assert not menu.exists() and not shutil.which("python.exe",path=env["PATH"])
        cli = app/"cache-sentinel.exe"

        def install(*opts):
            result = subprocess.run([setup, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                                     "/LOG="+str(base/"setup.log"), *opts], env=env, timeout=90)
            if result.returncode:
                log = (base/"setup.log").read_text(encoding="utf-8-sig", errors="replace")
                print(log.split("Rolling back")[0][-1000:])
                result.check_returncode()
            assert menu.exists() and cli.exists()
            assert run("--version").strip().startswith("1.1.0-rc.")
            assert not (app/"python.exe").exists()

        def run(*args):
            return subprocess.check_output([cli,"-I",app/"launch.py",*args],cwd=base, env=env,
                                           timeout=45,text=True,encoding="utf8")

        def sample(n):
            with fixture.open("a",encoding="ascii") as f:
                f.write(json.dumps(dict(type="token_usage_record",timestamp="2026-01-01T00:00:00Z",
                    payload=dict(response_id=str(n),usage=dict(input_tokens=100,cached_input_tokens=80))))+"\n")

        def status():
            return json.loads(run("status","--json"))

        def uninstall():
            result = subprocess.run([app/"unins000.exe","/VERYSILENT","/SUPPRESSMSGBOXES","/NORESTART",
                                     "/LOG="+str(base/"uninstall.log")], cwd=base,env=env,timeout=90)
            if result.returncode:
                print((base/"uninstall.log").read_text(encoding="utf-8-sig", errors="replace")[-760:])
                result.check_returncode()
            time.sleep(1)
            for _ in range(50):
                if not app.exists():
                    break
                time.sleep(.1)
            assert not any(p.exists() for p in (menu, boot, cli))
            if fixture.stat().st_size > 300:
                assert (state/"status.json").exists()
            if app.exists():
                assert not list(app.rglob("*")), [p.name for p in app.rglob("*")][:12]

        sample(1)
        try:
            install("/LANG=es", "/TASKS=startup,skill")
            probe = 'from cache_sentinel.desktop import toast; print(toast("SIMULATED / PRUEBA <&>", preview=True))'
            assert subprocess.check_output([cli,"-I","-B","-c",probe],env=env,cwd=base).strip()==b"prepared"
            sender = 'from cache_sentinel.desktop import toast; print(toast("PRUEBA SIMULADA · Cache Sentinel 1.1.0-rc.2"))'
            delivery = subprocess.check_output([cli,"-I","-B","-c",sender], env=env, cwd=base).strip()
            print("Windows toast", delivery,flush=True)
            assert delivery.endswith((b"submitted",b"disabled"))
            assert boot.exists() and skill.exists()
            assert "notifications=0" in (app/"preferences.ini").read_text()
            assert "language=es" in (app/"preferences.ini").read_text()
            print("Spanish install, isolated shortcut and skill OK", flush=True)
            run("start","--mode","monitor","--idle-minutes","42")
            assert status()["running"] and status()["totals"]["cached"] == 80
            first_pid = status()["watcher_pid"]
            assert status()["watcher_version"] == run("--version").strip()
            run("open")
            run("login")
            assert status()["watcher_pid"] == first_pid
            sample(2)
            for _ in range(12):
                time.sleep(.5)
                if status()["totals"]["input"] == 200:
                    break
            assert status()["totals"]["input"] == 200
            install("/LANG=en")
            assert not status()["running"]
            assert boot.exists() and skill.exists()
            assert "notifications=0" in (app/"preferences.ini").read_text()
            assert status()["totals"]["cached"] == 160
            previous = (state / "status.json").stat().st_mtime_ns
            child = subprocess.Popen([app/"Cache Sentinel.exe", "-I",app/"launch.py","login"],
                                     cwd=base, env=env)
            try:
                for _ in range(30):
                    time.sleep(.2)
                    if status()["running"] and (state / "status.json").stat().st_mtime_ns > previous:
                        break
                assert status()["running"] and status()["mode"] == "monitor" and status()["idle_minutes"] == 42
                measure(child)
            finally:
                run("stop-installed")
                child.wait(timeout=15)
            print("Upgrade with running watcher, preferences and data OK",flush=True)
            install("/LANG=en","/TASKS=notifications")
            assert not boot.exists() and not skill.exists()
            assert "notifications=1" in (app/"preferences.ini").read_text()
            run("start")
            uninstall()
            assert not skill.exists()
            print("Uninstall while running, private history preserved",flush=True)
            install("/LANG=es","/TASKS=skill")
            assert status()["totals"]["input"] == 200
            skill.write_text("local edit")
            install("/LANG=es","/TASKS=skill")
            assert skill.read_text()=="local edit"
            uninstall()
            assert skill.read_text()=="local edit"
            install("/LANG=en","/TASKS=skill")
            assert skill.read_text()=="local edit"
            uninstall()
            assert skill.read_text()=="local edit"
            print("Reinstall and modified skill preserved",flush=True)
        finally:
            if cli.is_file():
                run("stop-installed")
                uninstall()


if __name__ == "__main__":
    test()
