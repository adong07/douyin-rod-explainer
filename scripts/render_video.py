# -*- coding: utf-8 -*-
"""Render <project>/video.html to 1440x1080 MP4 or preview keyframes via Chrome CDP + local HTTP + PyAV."""

import argparse
import base64
import functools
import http.server
import io
import json
import os
import socket
import socketserver
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from _common import find_chrome_exe, init_pylibs

init_pylibs()

import av
import numpy as np
from PIL import Image

WIDTH = 1440
HEIGHT = 1080


class SimpleCDPClient:
    """Minimal RFC 6455 WebSocket client for Chrome DevTools Protocol."""

    def __init__(self, ws_url: str):
        parsed = urllib.parse.urlparse(ws_url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 80
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query

        self.sock = socket.create_connection((host, port), timeout=60.0)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {path} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            f"Upgrade: websocket\r\n"
            f"Connection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\n"
            f"Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode("ascii"))

        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("WebSocket handshake failed: connection closed")
            buf += chunk
        header_end = buf.index(b"\r\n\r\n") + 4
        header = buf[:header_end].decode("latin1")
        if "101" not in header.splitlines()[0]:
            raise RuntimeError(f"WebSocket handshake failed:\n{header}")
        self._extra = buf[header_end:]
        self._cmd_id = 0

    def _recv_exact(self, n: int) -> bytes:
        chunks = []
        if self._extra:
            take = min(n, len(self._extra))
            chunks.append(self._extra[:take])
            self._extra = self._extra[take:]
            n -= take
        while n > 0:
            data = self.sock.recv(min(65536, n))
            if not data:
                raise ConnectionError("WebSocket closed unexpectedly")
            chunks.append(data)
            n -= len(data)
        return b"".join(chunks)

    def _send_frame(self, opcode: int, payload: bytes):
        mask = os.urandom(4)
        length = len(payload)
        header = bytearray([0x80 | (opcode & 0x0F)])
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self.sock.sendall(bytes(header) + masked)

    def _recv_message(self) -> str:
        msg_chunks = []
        while True:
            b1, b2 = self._recv_exact(2)
            fin = (b1 & 0x80) != 0
            opcode = b1 & 0x0F
            masked = (b2 & 0x80) != 0
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]
            mask_key = self._recv_exact(4) if masked else None
            payload = self._recv_exact(length)
            if mask_key:
                payload = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))
            if opcode == 0x8:
                raise ConnectionError("WebSocket closed by browser")
            if opcode == 0x9:
                self._send_frame(0xA, payload)
                continue
            if opcode == 0xA:
                continue
            msg_chunks.append(payload)
            if fin:
                return b"".join(msg_chunks).decode("utf-8")

    def call(self, method: str, params: dict | None = None) -> dict:
        self._cmd_id += 1
        cid = self._cmd_id
        msg = json.dumps({"id": cid, "method": method, "params": params or {}})
        self._send_frame(0x1, msg.encode("utf-8"))
        while True:
            raw = self._recv_message()
            data = json.loads(raw)
            if data.get("id") == cid:
                if "error" in data:
                    raise RuntimeError(f"CDP error on {method}: {data['error']}")
                return data.get("result", {})

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_local_server(directory: Path):
    handler = functools.partial(QuietHandler, directory=str(directory))
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def launch_chrome(url: str, port: int, user_data_dir: str):
    chrome_exe = find_chrome_exe()
    cmd = [
        chrome_exe,
        "--headless=new",
        f"--remote-debugging-port={port}",
        f"--user-data-dir={user_data_dir}",
        f"--window-size={WIDTH},{HEIGHT}",
        "--force-device-scale-factor=1",
        "--disable-gpu-sandbox",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-background-timer-throttling",
        "--disable-renderer-backgrounding",
    ]
    if os.name != "nt":
        cmd.extend(["--no-sandbox", "--disable-dev-shm-usage"])
    cmd.append(url)
    return subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def wait_for_page_ws(port: int, timeout: float = 20.0) -> str:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=2.0) as resp:
                targets = json.loads(resp.read().decode("utf-8"))
                for t in targets:
                    if t.get("type") == "page" and "video.html" in t.get("url", ""):
                        return t["webSocketDebuggerUrl"]
        except Exception:
            pass
        time.sleep(0.15)
    raise TimeoutError("Timed out waiting for Chrome page target")


def wait_video_ready(cdp: SimpleCDPClient, timeout: float = 30.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        res = cdp.call("Runtime.evaluate", {"expression": "Boolean(window.__videoReady)", "returnByValue": True})
        if res.get("result", {}).get("value") is True:
            return
        time.sleep(0.1)
    raise TimeoutError("Timed out waiting for window.__videoReady")


def step_and_capture(cdp: SimpleCDPClient, t: float, fmt: str = "jpeg", quality: int = 94) -> bytes:
    cdp.call("Runtime.evaluate", {"expression": f"window.__setVideoTime({t:.6f});", "returnByValue": False})
    params = {"format": fmt}
    if fmt == "jpeg":
        params["quality"] = quality
    res = cdp.call("Page.captureScreenshot", params)
    return base64.b64decode(res["data"])


def run_keyframes(cdp: SimpleCDPClient, timeline: dict, preview_dir: Path):
    preview_dir.mkdir(parents=True, exist_ok=True)
    targets = []
    for sc in timeline["scenes"]:
        s_num = sc["scene"]
        beats = sc["beats"]
        if len(beats) >= 3:
            b_mid = beats[len(beats) // 2]
            b_end = beats[-1]
            targets.append((s_num, b_mid["beat"], (b_mid["audio_start_sec"] + b_mid["audio_end_sec"]) * 0.5))
            targets.append((s_num, b_end["beat"], (b_end["audio_start_sec"] + b_end["audio_end_sec"]) * 0.5))
        else:
            b0 = beats[0]
            targets.append((s_num, b0["beat"], (b0["audio_start_sec"] + b0["audio_end_sec"]) * 0.5))

    for s_num, b_num, t_val in targets:
        png_bytes = step_and_capture(cdp, t_val, fmt="png")
        out_file = preview_dir / f"s{s_num:02d}_b{b_num:02d}_{t_val:06.2f}s.png"
        out_file.write_bytes(png_bytes)
        im = Image.open(io.BytesIO(png_bytes))
        print(f"Saved {out_file.name} ({im.size})")


def run_full_render(cdp: SimpleCDPClient, timeline: dict, silent_mp4: Path, fps: int, crf: int):
    silent_mp4.parent.mkdir(parents=True, exist_ok=True)
    duration = float(timeline["total_duration"])
    total_frames = int(round(duration * fps))

    container = av.open(str(silent_mp4), mode="w", options={"movflags": "faststart"})
    stream = container.add_stream("libx264", rate=fps)
    stream.width = WIDTH
    stream.height = HEIGHT
    stream.pix_fmt = "yuv420p"
    stream.options = {"preset": "medium", "crf": str(crf)}

    t0 = time.time()
    try:
        for f_idx in range(total_frames):
            t_val = min(duration - 0.001, f_idx / float(fps))
            jpg_bytes = step_and_capture(cdp, t_val, fmt="jpeg", quality=94)
            im = Image.open(io.BytesIO(jpg_bytes)).convert("RGB")
            if im.size != (WIDTH, HEIGHT):
                im = im.resize((WIDTH, HEIGHT), Image.LANCZOS)
            frame = av.VideoFrame.from_ndarray(np.asarray(im), format="rgb24")
            frame.pts = f_idx
            for pkt in stream.encode(frame):
                container.mux(pkt)

            if (f_idx + 1) % 150 == 0 or f_idx == total_frames - 1:
                elapsed = time.time() - t0
                fps_rate = (f_idx + 1) / max(elapsed, 0.01)
                eta = (total_frames - f_idx - 1) / max(fps_rate, 0.01)
                print(f"Rendered {f_idx + 1}/{total_frames} frames ({fps_rate:.1f} fps, ETA {eta:.0f}s)")
        for pkt in stream.encode():
            container.mux(pkt)
    finally:
        container.close()
    print(f"Saved silent MP4: {silent_mp4} ({total_frames} frames, {total_frames / fps:.3f}s)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True, help="Project folder containing video.html and timeline.json")
    parser.add_argument("--keyframes", action="store_true", help="Render keyframe PNG previews")
    parser.add_argument("--render", action="store_true", help="Render full 1440x1080 MP4")
    parser.add_argument("--fps", type=int, default=None, help="FPS override (defaults to project_spec meta.fps or 60)")
    parser.add_argument("--crf", type=int, default=17)
    args = parser.parse_args()

    if not args.keyframes and not args.render:
        parser.print_help()
        return

    proj_dir = Path(args.project).resolve()
    html_path = proj_dir / "video.html"
    tl_path = proj_dir / "timeline.json"
    assert html_path.exists(), f"Missing {html_path}"
    assert tl_path.exists(), f"Missing {tl_path}"
    timeline = json.loads(tl_path.read_text(encoding="utf-8"))
    spec_path = proj_dir / "project_spec.json"
    spec_fps = 60
    if spec_path.exists():
        spec_fps = int(json.loads(spec_path.read_text(encoding="utf-8")).get("meta", {}).get("fps", 60))
    fps = args.fps if args.fps is not None else spec_fps

    httpd, http_port = start_local_server(proj_dir)
    cdp_port = find_free_port()
    tmp_dir = tempfile.mkdtemp(prefix="dte_cdp_")
    url = f"http://127.0.0.1:{http_port}/video.html"
    proc = launch_chrome(url, cdp_port, tmp_dir)
    cdp = None
    try:
        ws_url = wait_for_page_ws(cdp_port)
        cdp = SimpleCDPClient(ws_url)
        cdp.call("Emulation.setDeviceMetricsOverride", {
            "width": WIDTH,
            "height": HEIGHT,
            "deviceScaleFactor": 1,
            "mobile": False,
        })
        wait_video_ready(cdp)
        if args.keyframes:
            run_keyframes(cdp, timeline, proj_dir / "preview_frames")
        if args.render:
            run_full_render(cdp, timeline, proj_dir / "output" / "video_silent.mp4", fps, args.crf)
    finally:
        if cdp is not None:
            cdp.close()
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        httpd.shutdown()


if __name__ == "__main__":
    main()
