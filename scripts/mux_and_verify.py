# -*- coding: utf-8 -*-
"""Mux <project>/output/video_silent.mp4 + <project>/audio/master_mix.wav into final MP4 using PyAV and verify."""

import argparse
import json
import sys
import wave
from pathlib import Path
import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from _common import init_pylibs

init_pylibs()

import av


def read_wav_stereo(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32767.0
    return arr.reshape(-1, ch), sr


def mux_mp4(silent_mp4: Path, master_wav: Path, final_mp4: Path):
    assert silent_mp4.exists(), f"Missing {silent_mp4}"
    assert master_wav.exists(), f"Missing {master_wav}"

    audio_samples, sr = read_wav_stereo(master_wav)
    in_vid = av.open(str(silent_mp4), mode="r")
    in_vstream = in_vid.streams.video[0]

    out = av.open(str(final_mp4), mode="w", options={"movflags": "faststart"})
    out_vstream = out.add_stream_from_template(in_vstream)
    out_astream = out.add_stream("aac", rate=sr)
    out_astream.layout = "stereo"
    out_astream.bit_rate = 192000

    for pkt in in_vid.demux(in_vstream):
        if pkt.dts is None:
            continue
        pkt.stream = out_vstream
        out.mux(pkt)
    in_vid.close()

    frame_size = out_astream.codec_context.frame_size or 1024
    total = len(audio_samples)
    pts = 0
    for start in range(0, total, frame_size):
        chunk = audio_samples[start : start + frame_size]
        if len(chunk) < frame_size:
            pad = np.zeros((frame_size - len(chunk), 2), dtype=np.float32)
            chunk = np.vstack([chunk, pad])
        planar = np.ascontiguousarray(chunk.T, dtype=np.float32)
        aframe = av.AudioFrame.from_ndarray(planar, format="fltp", layout="stereo")
        aframe.sample_rate = sr
        aframe.pts = pts
        pts += frame_size
        for pkt in out_astream.encode(aframe):
            out.mux(pkt)
    for pkt in out_astream.encode():
        out.mux(pkt)

    out.close()
    print(f"Muxed {final_mp4} ({final_mp4.stat().st_size} bytes)")


def verify_and_extract(final_mp4: Path, verify_dir: Path, timeline: dict):
    container = av.open(str(final_mp4), mode="r")
    v = container.streams.video[0]
    a = container.streams.audio[0]
    vdur = float(v.duration * v.time_base) if v.duration else float(container.duration / av.time_base)
    adur = float(a.duration * a.time_base) if a.duration else float(container.duration / av.time_base)
    assert v.width == 1440 and v.height == 1080, f"Unexpected size {v.width}x{v.height}"
    assert abs(vdur - adur) <= 0.10, f"Audio/video duration mismatch: {vdur:.3f}s vs {adur:.3f}s"

    print(
        f"VERIFY VIDEO: {v.codec_context.name} {v.width}x{v.height} "
        f"pix_fmt={v.pix_fmt} fps={float(v.average_rate):.2f} frames={v.frames} dur={vdur:.3f}s"
    )
    print(
        f"VERIFY AUDIO: {a.codec_context.name} {a.sample_rate}Hz "
        f"channels={a.channels} dur={adur:.3f}s diff={abs(vdur - adur):.3f}s"
    )

    sq_sum = 0.0
    count = 0
    for af in container.decode(audio=0):
        arr = af.to_ndarray().astype(np.float32)
        sq_sum += float(np.sum(arr ** 2))
        count += arr.size
    rms = float(np.sqrt(sq_sum / max(count, 1)))
    assert rms > 0.03, f"Audio too quiet/silent: rms={rms:.4f}"
    print(f"VERIFY AUDIO RMS: {rms:.4f}")
    container.close()

    dur = float(timeline["total_duration"])
    targets = [
        min(dur * 0.08, dur - 0.5),
        min(dur * 0.25, dur - 0.5),
        min(dur * 0.62, dur - 0.5),
        max(0.5, dur - 4.0),
    ]
    verify_dir.mkdir(parents=True, exist_ok=True)
    c2 = av.open(str(final_mp4), mode="r")
    for ts in targets:
        c2.seek(int(ts * av.time_base), any_frame=False, backward=True)
        for frame in c2.decode(video=0):
            ft = float(frame.pts * frame.time_base)
            if ft >= ts - 0.05:
                out_png = verify_dir / f"verify_mp4_{int(round(ts)):03d}s.png"
                frame.to_image().save(str(out_png))
                print(f"Extracted {out_png.name} at {ft:.2f}s ({frame.width}x{frame.height})")
                break
    c2.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    args = parser.parse_args()

    proj_dir = Path(args.project).resolve()
    spec = json.loads((proj_dir / "project_spec.json").read_text(encoding="utf-8"))
    tl = json.loads((proj_dir / "timeline.json").read_text(encoding="utf-8"))
    slug = spec.get("meta", {}).get("slug", "explainer_video")

    silent_mp4 = proj_dir / "output" / "video_silent.mp4"
    master_wav = proj_dir / "audio" / "master_mix.wav"
    final_mp4 = proj_dir / "output" / f"{slug}.mp4"
    verify_dir = proj_dir / "preview_frames"

    mux_mp4(silent_mp4, master_wav, final_mp4)
    verify_and_extract(final_mp4, verify_dir, tl)


if __name__ == "__main__":
    main()
