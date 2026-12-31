"""Build with Python 3.10+, Pillow and a portable Inno Setup 6 compiler."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import uuid
from zipfile import ZipFile, ZIP_DEFLATED

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".local/build-win"
OUT = ROOT / "dist"
APP = WORK / "payload"
sys.path.insert(0, str(ROOT))
from cache_sentinel import VERSION


def verified(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Checksum mismatch for {path.name}")


def prepare():
    APP.mkdir()
    with ZipFile(WORK / "embed.zip") as package:
        package.extractall(APP)
    (APP / "pythonw.exe").rename(APP / "Cache Sentinel.exe")
    (APP / "python.exe").rename(APP / "cache-sentinel.exe")
    (APP / "python313._pth").write_text("python313.zip\n.\n", encoding="ascii")
    allowed = {"__init__", "__main__", "reader", "report", "pricing", "advisor", "watch", "assist", "desktop"}
    if {p.stem for p in (ROOT/"cache_sentinel").glob("*.py")} != allowed:
        raise ValueError("Check the module list before packaging.")
    (APP / "cache_sentinel").mkdir()
    for src in (ROOT / "cache_sentinel").glob("*.py"):
        shutil.copyfile(src, APP / "cache_sentinel" / src.name)
    shutil.copyfile(ROOT / "windows/launch.py", APP / "launch.py")
    shutil.copyfile(ROOT / "LICENSE", APP / "Cache-Sentinel-LICENSE.txt")
    shutil.copyfile(ROOT / "skills/cache-sentinel/SKILL.md", APP / "skill.md")
    logo = Image.open(ROOT / "logo.png").convert("RGBA")
    logo = ImageOps.contain(logo, (256, 256), Image.Resampling.LANCZOS)
    logo.save(APP / "logo.png")
    logo.save(APP / "CacheSentinel.ico", sizes=[(x,x) for x in (16,20,24,32,40,48,64,96,128,256)])
    for file, size in (("logo", (165,165)), ("banner", (492,942))):
        im = Image.open(ROOT / (file + ".png")).convert("RGBA")
        panel = Image.new("RGB", size, "#071a2d")
        image = ImageOps.contain(im, (size[0]-12, size[1]-12), Image.Resampling.LANCZOS)
        panel.paste(image, ((size[0]-image.width)//2, (size[1]-image.height)//2), image)
        panel.save(WORK / (file + ".bmp"))


def build():
    verified(WORK/"embed.zip", "9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38")
    if APP.exists():
        # Use a fresh payload on each build. Never package files from older builds.
        if APP.is_symlink() or APP.resolve().parent != WORK.resolve():
            raise ValueError("Unexpected staging path")
        APP.rename(WORK / ("payload-" + uuid.uuid4().hex))
    OUT.mkdir(exist_ok=True)
    prepare()
    test = sys.argv[1:] == ["--test"]
    flags = ["/DTestBuild"] if test else []
    subprocess.run([WORK/"compiler/ISCC.exe", "/Qp", "/DVersion="+VERSION, *flags,
                    ROOT/"windows/setup.iss"], check=True)
    artifacts = [OUT / ("CacheSentinel-Test.exe" if test else "CacheSentinel-Setup.exe")]
    if not test:
        source = OUT / f"cache-sentinel-{VERSION}.zip"
        names = subprocess.check_output(["git","ls-files","-z"],cwd=ROOT).decode().strip("\0").split("\0")
        folders = {".github", "cache_sentinel", "docs", "skills", "tests", "windows"}
        files = {".gitignore", "CHANGELOG.md", "README.es.md", "README.md", "LICENSE",
                 "banner.png", "logo.png", "install.py"}
        with ZipFile(source,"w",compression=ZIP_DEFLATED,compresslevel=9) as z:
            for name in names:
                if name == "AGENTS.md":
                    continue
                if (name not in files and name.split("/")[0] not in folders) or (
                        Path(name).suffix.lower() not in ("", ".md", ".png", ".py", ".ps1", ".yml", ".iss")
                        or "autorouter" in name.lower() or Path(name).is_symlink()):
                    raise ValueError("Unexpected file")
                z.write(ROOT/name, source.stem + "/" + name)
        artifacts.append(source)
    for file in artifacts:
        sha = hashlib.sha256(file.read_bytes()).hexdigest()
        file.with_suffix(file.suffix+".sha256").write_text(sha+"  "+file.name+"\n",encoding="ascii")
        print(file.name, file.stat().st_size, sha)


if __name__ == "__main__":
    build()
