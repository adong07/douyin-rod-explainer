# -*- coding: utf-8 -*-
"""Environment checker & optional one-click installer for douyin-rod-explainer."""

import argparse
import importlib
import json
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from _common import find_chrome_exe, init_pylibs

init_pylibs()


def check_env() -> bool:
    ok = True
    print(f"[Python] {sys.version.split()[0]} ({sys.executable})")

    for tool in ("ffmpeg", "ffprobe"):
        path = shutil.which(tool)
        print(f"[{tool}] {'OK: ' + path if path else 'MISSING (install ffmpeg)'}")
        if not path:
            ok = False

    try:
        chrome = find_chrome_exe()
        print(f"[browser] OK: {chrome}")
    except FileNotFoundError as exc:
        print(f"[browser] MISSING: {exc}")
        ok = False

    req_pkgs = [
        ("av", "av"),
        ("numpy", "numpy"),
        ("PIL", "Pillow"),
        ("soundfile", "soundfile"),
        ("cv2", "opencv-python-headless"),
    ]
    for mod, pkg in req_pkgs:
        try:
            importlib.import_module(mod)
            print(f"[pkg:{pkg}] OK")
        except ImportError:
            print(f"[pkg:{pkg}] MISSING")
            ok = False

    for mod, note in [("edge_tts", "fallback TTS when Breeze-TTS-2 is offline"), ("demucs", "optional BGM extraction")]:
        try:
            importlib.import_module(mod)
            print(f"[opt:{mod}] OK ({note})")
        except ImportError:
            print(f"[opt:{mod}] not installed ({note})")

    try:
        with urllib.request.urlopen("http://127.0.0.1:8080/health", timeout=2.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        print(f"[Breeze-TTS-2] ONLINE: {data}")
    except Exception:
        print("[Breeze-TTS-2] offline at http://127.0.0.1:8080 (auto mode will use edge-tts fallback)")

    return ok


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--install", action="store_true", help="Install missing Python packages from requirements.txt")
    args = parser.parse_args()

    if args.install:
        req = SKILL_DIR / "requirements.txt"
        print(f"Installing Python dependencies from {req}...")
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", str(req)], check=True)

    healthy = check_env()
    if not healthy:
        print("\nEnvironment check found missing required dependencies above.")
        sys.exit(1)
    print("\nAll required dependencies are ready!")


if __name__ == "__main__":
    main()
