# -*- coding: utf-8 -*-
"""Mix TTS WAVs + bundled/project author BGM + crisp UI SFX into master_mix.wav, SRT, and douyin_caption.txt."""

import argparse
import json
import sys
import wave
from pathlib import Path
import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from _common import init_pylibs

init_pylibs()

import av
import soundfile as sf

BUNDLED_BGM = SKILL_DIR / "assets" / "author_bgm.wav"
SR_OUT = 44100


def read_wav_mono(path: str) -> tuple[np.ndarray, int]:
    with wave.open(path, "rb") as wf:
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32767.0
    return arr, sr


def write_wav_stereo(path: Path, stereo: np.ndarray, sr: int = SR_OUT):
    pcm = np.clip(stereo, -1.0, 1.0)
    pcm16 = (pcm * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(int(sr))
        wf.writeframes(pcm16.tobytes())


def resample_mono_av(samples: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
    if src_sr == dst_sr:
        return samples.astype(np.float32)
    resampler = av.AudioResampler(format="flt", layout="mono", rate=dst_sr)
    frame = av.AudioFrame.from_ndarray(samples.reshape(1, -1).astype(np.float32), format="flt", layout="mono")
    frame.sample_rate = src_sr
    chunks = [rf.to_ndarray().reshape(-1) for rf in resampler.resample(frame)]
    chunks.extend(rf.to_ndarray().reshape(-1) for rf in resampler.resample(None))
    return np.concatenate(chunks).astype(np.float32) if chunks else np.array([], dtype=np.float32)


def resample_stereo_av(stereo: np.ndarray, src_sr: int, dst_sr: int) -> np.ndarray:
    if src_sr == dst_sr:
        return stereo.astype(np.float32)
    l = resample_mono_av(stereo[:, 0], src_sr, dst_sr)
    r = resample_mono_av(stereo[:, 1], src_sr, dst_sr)
    n = min(len(l), len(r))
    return np.stack([l[:n], r[:n]], axis=1)


def sfx_whoosh(sr: int = SR_OUT, dur: float = 0.18) -> np.ndarray:
    n = int(dur * sr)
    t = np.linspace(0.0, 1.0, n, dtype=np.float32)
    rng = np.random.default_rng(7)
    noise = rng.normal(0.0, 1.0, n).astype(np.float32)
    win = 30
    smooth = np.convolve(noise, np.ones(win, dtype=np.float32) / win, mode="same")
    sweep = np.sin(2.0 * np.pi * (160.0 + 360.0 * t) * (t * dur))
    env = (np.maximum(0.0, np.sin(np.pi * t)) ** 1.5) * 0.11
    sig = (0.7 * smooth + 0.3 * sweep * 0.32) * env
    return np.stack([sig, sig], axis=1)


def sfx_click(sr: int = SR_OUT, dur: float = 0.045) -> np.ndarray:
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float32) / sr
    freq = 920.0 * np.exp(-t * 42.0) + 280.0
    phase = 2.0 * np.pi * np.cumsum(freq) / sr
    env = np.exp(-t * 75.0) * 0.16
    sig = np.sin(phase) * env
    return np.stack([sig, sig], axis=1)


def sfx_ding(sr: int = SR_OUT, dur: float = 0.36) -> np.ndarray:
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float32) / sr
    sig = (0.65 * np.sin(2.0 * np.pi * 987.77 * t) + 0.35 * np.sin(2.0 * np.pi * 1479.98 * t)) * np.exp(-t * 9.0) * 0.14
    return np.stack([sig, sig], axis=1)


def load_looped_bgm(bgm_path: Path, duration_sec: float, target_rms: float = 0.022, sr: int = SR_OUT) -> np.ndarray:
    data, src_sr = sf.read(str(bgm_path), dtype="float32")
    if data.ndim == 1:
        data = np.stack([data, data], axis=1)
    elif data.shape[1] > 2:
        data = data[:, :2]
    data = resample_stereo_av(data, src_sr, sr)

    target_n = int(round(duration_sec * sr))
    if len(data) >= target_n:
        out = data[:target_n].copy()
    else:
        xf_n = min(int(1.0 * sr), len(data) // 4)
        out = np.zeros((target_n, 2), dtype=np.float32)
        pos = 0
        first = True
        while pos < target_n:
            if first:
                take = min(len(data), target_n - pos)
                out[pos:pos + take] = data[:take]
                pos += len(data) - xf_n
                first = False
            else:
                fade_in = np.linspace(0.0, 1.0, xf_n, dtype=np.float32)[:, None]
                fade_out = 1.0 - fade_in
                if pos + xf_n <= target_n:
                    out[pos:pos + xf_n] = out[pos:pos + xf_n] * fade_out + data[:xf_n] * fade_in
                rem = target_n - (pos + xf_n)
                if rem > 0:
                    body = min(len(data) - xf_n, rem)
                    out[pos + xf_n:pos + xf_n + body] = data[xf_n:xf_n + body]
                pos += len(data) - xf_n

    cur_rms = float(np.sqrt(np.mean(out ** 2)))
    if cur_rms > 1e-6:
        out *= target_rms / cur_rms

    fade_in_n = int(0.35 * sr)
    fade_out_n = int(1.4 * sr)
    if 0 < fade_in_n < target_n:
        out[:fade_in_n] *= np.linspace(0.0, 1.0, fade_in_n, dtype=np.float32)[:, None]
    if 0 < fade_out_n < target_n:
        out[-fade_out_n:] *= np.linspace(1.0, 0.0, fade_out_n, dtype=np.float32)[:, None]
    return out


def overlay(buf: np.ndarray, clip: np.ndarray, start_sec: float, sr: int = SR_OUT):
    idx = int(round(start_sec * sr))
    if idx < 0 or idx >= len(buf):
        return
    end = min(len(buf), idx + len(clip))
    n = end - idx
    if n > 0:
        buf[idx:end] += clip[:n]


def fmt_srt_time(sec: float) -> str:
    ms = int(round(max(0.0, sec) * 1000.0))
    h = ms // 3600000
    m = (ms % 3600000) // 60000
    s = (ms % 60000) // 1000
    rem = ms % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{rem:03d}"


def fmt_chapter_time(sec: float) -> str:
    s = int(round(max(0.0, sec)))
    return f"{s // 60:02d}:{s % 60:02d}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--bgm", default="", help="Optional BGM WAV override")
    parser.add_argument("--bgm-rms", type=float, default=0.022, help="Target BGM RMS level (default: 0.022)")
    args = parser.parse_args()

    proj_dir = Path(args.project).resolve()
    spec = json.loads((proj_dir / "project_spec.json").read_text(encoding="utf-8"))
    timeline = json.loads((proj_dir / "timeline.json").read_text(encoding="utf-8"))

    total_dur = float(timeline["total_duration"])
    if args.bgm:
        bgm_path = Path(args.bgm).resolve()
    elif (proj_dir / "assets" / "author_bgm.wav").exists():
        bgm_path = proj_dir / "assets" / "author_bgm.wav"
    else:
        bgm_path = BUNDLED_BGM
    assert bgm_path.exists(), f"Missing BGM WAV: {bgm_path}"
    print(f"Using BGM: {bgm_path}")

    mix = load_looped_bgm(bgm_path, total_dur, target_rms=float(args.bgm_rms), sr=SR_OUT)

    whoosh = sfx_whoosh()
    click = sfx_click()
    ding = sfx_ding()

    overlay(mix, ding, 0.04)
    for sc in timeline["scenes"]:
        if sc["scene"] > 1:
            overlay(mix, whoosh, max(0.0, sc["start_sec"] - 0.04))
        for bt in sc["beats"]:
            if bt["beat"] > 1:
                overlay(mix, click, max(0.0, bt["start_sec"]))

    last_sc = timeline["scenes"][-1]
    if len(last_sc["beats"]) >= 2:
        overlay(mix, ding, last_sc["beats"][-2]["start_sec"] + 0.8)
    overlay(mix, ding, last_sc["beats"][-1]["start_sec"] + 0.2)

    for bt in timeline["beats"]:
        mono, src_sr = read_wav_mono(bt["wav_path"])
        mono_44k = resample_mono_av(mono, src_sr, SR_OUT) * 0.94
        stereo = np.stack([mono_44k, mono_44k], axis=1)
        overlay(mix, stereo, bt["audio_start_sec"])

    peak = float(np.max(np.abs(mix)))
    if peak > 0.96:
        mix *= 0.94 / peak
    rms = float(np.sqrt(np.mean(mix ** 2)))
    assert rms > 0.03, f"Master mix RMS too low: {rms:.4f}"

    master_path = proj_dir / "audio" / "master_mix.wav"
    master_path.parent.mkdir(parents=True, exist_ok=True)
    write_wav_stereo(master_path, mix, SR_OUT)
    print(f"Saved {master_path} | dur={len(mix)/SR_OUT:.3f}s | peak={float(np.max(np.abs(mix))):.3f} | rms={rms:.4f}")

    out_dir = proj_dir / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = spec["meta"]["slug"]

    srt_lines = []
    for idx, bt in enumerate(timeline["beats"], start=1):
        srt_lines.append(
            f"{idx}\n{fmt_srt_time(bt['audio_start_sec'])} --> {fmt_srt_time(bt['audio_end_sec'])}\n{bt['sub_text']}\n"
        )
    (out_dir / f"{slug}.srt").write_text("\n".join(srt_lines), encoding="utf-8")

    cap = spec.get("caption", {})
    chapters = "\n".join(f"- {fmt_chapter_time(sc['start_sec'])} {sc['chapter']}" for sc in timeline["scenes"])
    caption_txt = (
        f"【抖音标题建议】\n{cap.get('title_suggestion', '')}\n\n"
        f"【简介文案】\n{cap.get('description', '')}\n"
        f"项目地址：{cap.get('repo_url', '')}\n\n"
        f"【章节要点】\n{chapters}\n\n"
        f"【推荐话题】\n{cap.get('hashtags', '')}\n"
    )
    (out_dir / "douyin_caption.txt").write_text(caption_txt, encoding="utf-8")
    print(f"Saved {out_dir / (slug + '.srt')} & {out_dir / 'douyin_caption.txt'}")


if __name__ == "__main__":
    main()
