# -*- coding: utf-8 -*-
"""Synthesize spoken Chinese beats via Breeze-TTS-2 (default CFG=3.5, Seed=41) with edge-tts fallback, pitch-preserving speedup, and timeline.json."""

import argparse
import asyncio
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import wave
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from _common import init_pylibs

init_pylibs()

import numpy as np

BUNDLED_REF_SEED41 = SKILL_DIR / "assets" / "ref_seed41.wav"
REF_TEXT = "你好，这是每期实用开源神器分享，声音清晰，自然流畅。"
VOICE_INSTRUCTION = "Speak clearly and naturally."
SAMPLE_RATE = 24000


def write_wav_mono(path: Path, samples: np.ndarray, sr: int = SAMPLE_RATE):
    pcm = np.clip(samples, -1.0, 1.0)
    pcm16 = (pcm * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(int(sr))
        wf.writeframes(pcm16.tobytes())


def read_wav_mono(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32767.0
    return arr, sr


def trim_and_normalize(
    samples: np.ndarray,
    sr: int,
    thresh_db: float = -40.0,
    pad_sec: float = 0.02,
    target_peak: float = 0.86,
) -> np.ndarray:
    thresh = 10.0 ** (thresh_db / 20.0)
    idx = np.where(np.abs(samples) > thresh)[0]
    if len(idx) > 0:
        pad = int(pad_sec * sr)
        start = max(0, int(idx[0]) - pad)
        end = min(len(samples), int(idx[-1]) + pad)
        samples = samples[start:end]
    peak = float(np.max(np.abs(samples))) if len(samples) > 0 else 0.0
    if peak > 1e-6:
        samples = samples * (target_peak / peak)
    return samples.astype(np.float32)


def time_stretch_ffmpeg(samples: np.ndarray, sr: int, tempo: float) -> np.ndarray:
    if abs(tempo - 1.0) < 1e-3:
        return samples
    with tempfile.TemporaryDirectory() as td:
        in_wav = Path(td) / "in.wav"
        out_wav = Path(td) / "out.wav"
        write_wav_mono(in_wav, samples, sr)
        for flt in (f"rubberband=tempo={tempo:.3f}:pitch=1.0", f"atempo={tempo:.3f}"):
            proc = subprocess.run(
                [
                    "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                    "-i", str(in_wav),
                    "-af", flt,
                    "-ar", str(sr), "-ac", "1", "-c:a", "pcm_s16le",
                    str(out_wav),
                ],
                capture_output=True,
                text=True,
            )
            if proc.returncode == 0 and out_wav.exists() and out_wav.stat().st_size > 512:
                stretched, _ = read_wav_mono(out_wav)
                if len(stretched) > int(0.4 * sr) and float(np.sqrt(np.mean(stretched ** 2))) > 0.01:
                    return stretched
        raise RuntimeError("ffmpeg time-stretch failed for both rubberband and atempo")


def check_breeze_health(server_url: str) -> dict | None:
    try:
        with urllib.request.urlopen(f"{server_url}/health", timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("status") == "ok":
            return data
    except Exception:
        return None
    return None


def _send_with_retry(req: urllib.request.Request, timeout: float = 120.0, max_retries: int = 3) -> bytes:
    for attempt in range(max_retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            if e.code == 409 and attempt < max_retries - 1:
                time.sleep(1.0)
                continue
            raise RuntimeError(f"HTTP {e.code} from Breeze-TTS-2: {err_body}") from e


def post_form_urlencoded(server_url: str, fields: dict[str, str], timeout: float = 120.0) -> bytes:
    body = urllib.parse.urlencode(fields).encode("utf-8")
    req = urllib.request.Request(
        f"{server_url}/v1/audio/speech",
        data=body,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    return _send_with_retry(req, timeout=timeout)


def post_multipart(
    server_url: str,
    fields: dict[str, str],
    file_field: str,
    filename: str,
    file_bytes: bytes,
    timeout: float = 120.0,
) -> bytes:
    boundary = f"----BreezeBoundary{uuid.uuid4().hex}"
    chunks: list[bytes] = []
    for k, v in fields.items():
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode("utf-8"))
        chunks.append(str(v).encode("utf-8"))
        chunks.append(b"\r\n")
    chunks.append(f"--{boundary}\r\n".encode("utf-8"))
    chunks.append(
        f'Content-Disposition: form-data; name="{file_field}"; filename="{filename}"\r\n'.encode("utf-8")
    )
    chunks.append(b"Content-Type: audio/wav\r\n\r\n")
    chunks.append(file_bytes)
    chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(chunks)

    req = urllib.request.Request(
        f"{server_url}/v1/audio/speech",
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    return _send_with_retry(req, timeout=timeout)


def pcm_s16le_to_float(pcm_bytes: bytes) -> np.ndarray:
    usable = len(pcm_bytes) - (len(pcm_bytes) % 2)
    if usable <= 0:
        raise RuntimeError("Empty PCM response from Breeze-TTS-2")
    return np.frombuffer(pcm_bytes[:usable], dtype=np.int16).astype(np.float32) / 32767.0


def ensure_reference(audio_dir: Path, server_url: str, cfg_scale: str, seed: str, force: bool = False) -> Path:
    ref_path = audio_dir / f"ref_seed{seed}.wav"
    if seed == "41" and abs(float(cfg_scale) - 3.5) < 1e-6 and BUNDLED_REF_SEED41.exists():
        if force or not ref_path.exists() or ref_path.stat().st_size <= 4096:
            shutil.copy2(BUNDLED_REF_SEED41, ref_path)
            print(f"Copied bundled reference voice {BUNDLED_REF_SEED41.name} -> {ref_path.name}")
        return ref_path

    if not force and ref_path.exists() and ref_path.stat().st_size > 4096:
        samples, sr = read_wav_mono(ref_path)
        rms = float(np.sqrt(np.mean(samples ** 2)))
        dur = len(samples) / sr
        if rms > 0.01 and 1.5 <= dur <= 7.0:
            print(f"Using cached reference {ref_path.name} ({dur:.2f}s, rms={rms:.4f})")
            return ref_path

    print(f"Stage A: Generating reference voice (cfg_scale={cfg_scale}, seed={seed})...")
    pcm = post_form_urlencoded(server_url, {
        "text": REF_TEXT,
        "instruction": VOICE_INSTRUCTION,
        "cfg_scale": cfg_scale,
        "seed": seed,
    })
    raw = pcm_s16le_to_float(pcm)
    raw = trim_and_normalize(raw, SAMPLE_RATE, pad_sec=0.05, target_peak=0.86)
    write_wav_mono(ref_path, raw, SAMPLE_RATE)
    print(f"Saved {ref_path.name}: dur={len(raw)/SAMPLE_RATE:.2f}s")
    return ref_path


def is_sane(samples: np.ndarray, tts_text: str) -> tuple[bool, float, float]:
    dur = len(samples) / SAMPLE_RATE
    rms = float(np.sqrt(np.mean(samples ** 2))) if len(samples) > 0 else 0.0
    max_dur = min(6.5, len(tts_text) * 0.45 + 1.2)
    ok = (not np.isnan(samples).any()) and (0.9 <= dur <= max_dur) and (rms > 0.01)
    return ok, dur, rms


def adjust_punctuation(text: str) -> str:
    if text.endswith("！"):
        return text[:-1] + "。"
    if text.endswith("。"):
        return text[:-1] + "！"
    return text + "。"


def synthesize_beat_breeze(
    server_url: str,
    text: str,
    ref_bytes: bytes,
    ref_name: str,
    wav_name: str,
    cfg_scale: str,
    seed: str,
    tempo: float,
) -> np.ndarray:
    for attempt, cur_text in enumerate([text, adjust_punctuation(text)]):
        pcm = post_multipart(
            server_url,
            fields={
                "text": cur_text,
                "ref_text": REF_TEXT,
                "cfg_scale": cfg_scale,
                "seed": seed,
            },
            file_field="ref_audio",
            filename=ref_name,
            file_bytes=ref_bytes,
        )
        raw = pcm_s16le_to_float(pcm)
        assert not np.isnan(raw).any(), f"NaN in {wav_name}"
        trimmed = trim_and_normalize(raw, SAMPLE_RATE, thresh_db=-42.0, pad_sec=0.03, target_peak=0.86)
        ok, dur, rms = is_sane(trimmed, text)
        if ok:
            fast = time_stretch_ffmpeg(trimmed, SAMPLE_RATE, tempo=tempo)
            return trim_and_normalize(fast, SAMPLE_RATE, thresh_db=-40.0, pad_sec=0.02, target_peak=0.86)
        print(f"WARNING {wav_name} attempt {attempt+1}: dur={dur:.2f}s, rms={rms:.4f}")
    raise RuntimeError(f"Beat {wav_name} failed sanity check (dur={dur:.2f}s, rms={rms:.4f})")


def synthesize_beat_edge(text: str, edge_voice: str, tempo: float) -> np.ndarray:
    try:
        import edge_tts
    except ImportError as exc:
        raise RuntimeError(
            "Breeze-TTS-2 is offline and edge-tts is not installed. Install edge-tts (`pip install edge-tts`) or start Breeze-TTS-2."
        ) from exc

    pct = int(round((tempo - 1.0) * 100.0))
    rate_str = f"{pct:+d}%"
    with tempfile.TemporaryDirectory() as td:
        mp3_path = Path(td) / "clip.mp3"
        wav_path = Path(td) / "clip.wav"
        asyncio.run(edge_tts.Communicate(text, voice=edge_voice, rate=rate_str).save(str(mp3_path)))
        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(mp3_path), "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le",
                str(wav_path),
            ],
            check=True,
        )
        samples, _ = read_wav_mono(wav_path)
    return trim_and_normalize(samples, SAMPLE_RATE, thresh_db=-40.0, pad_sec=0.02, target_peak=0.86)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True, help="Project folder containing project_spec.json")
    parser.add_argument("--engine", default="auto", choices=["auto", "breeze", "edge"], help="TTS backend (default: auto)")
    parser.add_argument("--server", default="http://127.0.0.1:8080", help="Breeze-TTS-2 URL")
    parser.add_argument("--cfg", default="3.5", help="Breeze-TTS-2 cfg_scale (default: 3.5)")
    parser.add_argument("--seed", default="41", help="Breeze-TTS-2 seed (default: 41)")
    parser.add_argument("--tempo", type=float, default=1.20, help="Speedup factor (default: 1.20)")
    parser.add_argument("--edge-voice", default="zh-CN-XiaoxiaoNeural", help="Fallback edge-tts voice")
    parser.add_argument("--force", action="store_true", help="Re-synthesize existing WAV clips")
    args = parser.parse_args()

    proj_dir = Path(args.project).resolve()
    spec_path = proj_dir / "project_spec.json"
    assert spec_path.exists(), f"Missing {spec_path}"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))

    audio_dir = proj_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)

    health = check_breeze_health(args.server) if args.engine in ("auto", "breeze") else None
    if args.engine == "breeze" and not health:
        raise RuntimeError(f"Breeze-TTS-2 server not reachable at {args.server}")

    use_breeze = health is not None
    if use_breeze:
        print(f"Breeze-TTS-2 health OK: {health}")
        ref_path = ensure_reference(audio_dir, args.server, str(args.cfg), str(args.seed), force=args.force)
        ref_bytes = ref_path.read_bytes()
    else:
        print(f"Breeze-TTS-2 offline -> using edge-tts fallback ({args.edge_voice}, tempo={args.tempo})")
        ref_path = None
        ref_bytes = b""

    scenes = spec["scenes"]
    beats_timeline = []
    scenes_timeline = []
    cursor = 0.0

    for s_idx, scene in enumerate(scenes):
        s_num = int(scene["scene"])
        n_beats = len(scene["beats"])
        scene_start = cursor
        scene_beats = []

        for b_idx, beat in enumerate(scene["beats"]):
            b_num = int(beat["beat"])
            wav_name = f"s{s_num:02d}_b{b_num:02d}.wav"
            wav_path = audio_dir / wav_name

            if not args.force and wav_path.exists() and wav_path.stat().st_size > 1024:
                samples, sr = read_wav_mono(wav_path)
            else:
                if use_breeze:
                    samples = synthesize_beat_breeze(
                        args.server, beat["tts_text"], ref_bytes, ref_path.name, wav_name,
                        str(args.cfg), str(args.seed), float(args.tempo),
                    )
                else:
                    samples = synthesize_beat_edge(beat["tts_text"], args.edge_voice, float(args.tempo))
                sr = SAMPLE_RATE
                write_wav_mono(wav_path, samples, sr)

            audio_dur = len(samples) / sr
            rms = float(np.sqrt(np.mean(samples ** 2)))
            assert rms > 0.02, f"Near-silent clip {wav_name}: rms={rms}"

            lead_in = 0.12 if (s_idx == 0 and b_idx == 0) else 0.0
            is_very_last = (s_idx == len(scenes) - 1) and (b_idx == n_beats - 1)
            is_scene_last = (b_idx == n_beats - 1)
            tail_pad = 0.90 if is_very_last else (0.15 if is_scene_last else 0.05)

            seg_start = cursor
            audio_start = seg_start + lead_in
            audio_end = audio_start + audio_dur
            seg_end = audio_end + tail_pad
            cursor = seg_end

            beat_entry = dict(beat)
            beat_entry.update({
                "scene": s_num,
                "chapter": scene["chapter"],
                "wav_path": str(wav_path),
                "start_sec": round(seg_start, 4),
                "end_sec": round(seg_end, 4),
                "audio_start_sec": round(audio_start, 4),
                "audio_end_sec": round(audio_end, 4),
                "audio_dur": round(audio_dur, 4),
            })
            beats_timeline.append(beat_entry)
            scene_beats.append(beat_entry)
            print(f"{wav_name}: dur={audio_dur:.2f}s | seg=[{seg_start:.2f}->{seg_end:.2f}] | rms={rms:.4f}")

        scenes_timeline.append({
            "scene": s_num,
            "id": scene["id"],
            "type": scene["type"],
            "chapter": scene["chapter"],
            "start_sec": round(scene_start, 4),
            "end_sec": round(cursor, 4),
            "beats": scene_beats,
        })

    speaker_label = (
        f"Breeze-TTS-2-CFG{args.cfg}-Seed{args.seed}-Tempo{args.tempo}"
        if use_breeze
        else f"EdgeTTS-{args.edge_voice}-Tempo{args.tempo}"
    )
    timeline = {
        "speaker": spec.get("meta", {}).get("speaker", speaker_label),
        "sample_rate": SAMPLE_RATE,
        "total_duration": round(cursor, 4),
        "total_beats": len(beats_timeline),
        "scenes": scenes_timeline,
        "beats": beats_timeline,
    }
    tl_path = proj_dir / "timeline.json"
    tl_path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {tl_path} | total_duration={cursor:.2f}s ({len(beats_timeline)} beats)")


if __name__ == "__main__":
    main()
