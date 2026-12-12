# -*- coding: utf-8 -*-
"""Shared cross-platform path and binary discovery helpers for douyin-rod-explainer."""

import glob
import os
import shutil
import sys
from pathlib import Path


def init_pylibs() -> None:
    """Optionally prepend external pylibs directory if configured or present."""
    candidates = [
        os.environ.get("DOUYIN_ROD_PYLIBS", "").strip(),
        r"D:\deepseekgongzuo\antigravity_douyin_v2\pylibs",
    ]
    for c in candidates:
        if c and os.path.isdir(c) and c not in sys.path:
            sys.path.insert(0, c)


def find_chrome_exe() -> str:
    """Locate Chrome / Chromium / Edge executable across Windows, macOS, and Linux."""
    for env_key in ("CHROME_EXE", "CHROME_PATH"):
        val = os.environ.get(env_key, "").strip()
        if val and os.path.isfile(val):
            return val

    for name in (
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser",
        "msedge",
        "chrome",
    ):
        found = shutil.which(name)
        if found:
            return found

    static_candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
    ]
    for path in static_candidates:
        if path and os.path.isfile(path):
            return path

    # Fallback: Playwright cached Chromium
    pw_globs = [
        os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux/chrome"),
        os.path.expanduser("~/Library/Caches/ms-playwright/chromium-*/chrome-mac/Chromium.app/Contents/MacOS/Chromium"),
        os.path.expandvars(r"%LOCALAPPDATA%\ms-playwright\chromium-*\chrome-win\chrome.exe"),
    ]
    for pat in pw_globs:
        matches = sorted(glob.glob(pat))
        if matches and os.path.isfile(matches[-1]):
            return matches[-1]

    raise FileNotFoundError(
        "Chrome/Chromium/Edge not found. Install Google Chrome/Chromium or set CHROME_EXE."
    )
