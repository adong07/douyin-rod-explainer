# -*- coding: utf-8 -*-
"""Capture ALL-BEAT + late-beat QA frames into <project>/preview_frames_qa/ via Chrome CDP."""

import argparse
import http.server
import json
import socket
import sys
import tempfile
import threading
from functools import partial
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import render_video as rv


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    args = parser.parse_args()

    proj_dir = Path(args.project).resolve()
    timeline = json.loads((proj_dir / "timeline.json").read_text(encoding="utf-8"))
    out_dir = proj_dir / "preview_frames_qa"
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.png"):
        old.unlink()

    targets = []
    for sc in timeline["scenes"]:
        s_num = sc["scene"]
        for bt in sc["beats"]:
            b_num = bt["beat"]
            dur = max(0.3, bt["audio_end_sec"] - bt["audio_start_sec"])
            t_mid = (bt["audio_start_sec"] + bt["audio_end_sec"]) * 0.5
            t_late = bt["audio_start_sec"] + 0.82 * dur
            targets.append((f"s{s_num:02d}_b{b_num:02d}_mid_{t_mid:05.2f}s.png", t_mid))
            targets.append((f"s{s_num:02d}_b{b_num:02d}_late_{t_late:05.2f}s.png", t_late))

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        http_port = s.getsockname()[1]
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        cdp_port = s.getsockname()[1]

    handler = partial(rv.QuietHandler, directory=str(proj_dir))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", http_port), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    with tempfile.TemporaryDirectory() as user_data:
        url = f"http://127.0.0.1:{http_port}/video.html"
        proc = rv.launch_chrome(url, cdp_port, str(user_data))
        try:
            ws_url = rv.wait_for_page_ws(cdp_port)
            cdp = rv.SimpleCDPClient(ws_url)
            try:
                cdp.call("Page.enable")
                cdp.call("Emulation.setDeviceMetricsOverride", {
                    "width": 1440,
                    "height": 1080,
                    "deviceScaleFactor": 1,
                    "mobile": False,
                })
                rv.wait_video_ready(cdp)
                for fname, t_val in targets:
                    png = rv.step_and_capture(cdp, t_val, fmt="png")
                    (out_dir / fname).write_bytes(png)
                    print(f"QA saved {fname} (t={t_val:.2f}s)")
            finally:
                cdp.close()
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
            httpd.shutdown()


if __name__ == "__main__":
    main()
