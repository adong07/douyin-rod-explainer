# -*- coding: utf-8 -*-
"""Extract clean instrumental BGM from any reference video/audio via ffmpeg + Demucs (htdemucs)."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPTS_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from _common import init_pylibs

init_pylibs()

import numpy as np
import soundfile as sf

DEFAULT_OUT = SKILL_DIR / "assets" / "author_bgm.wav"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Path to reference MP4/audio file")
    parser.add_argument("--output", default=str(DEFAULT_OUT), help="Output WAV path")
    args = parser.parse_args()

    try:
        import demucs  # noqa: F401
        import torch
    except ImportError as exc:
        raise RuntimeError(
            "demucs + torch are required to extract BGM from a new video (`pip install demucs`)."
        ) from exc

    src = Path(args.input).resolve()
    dst = Path(args.output).resolve()
    assert src.exists(), f"Missing input: {src}"
    dst.parent.mkdir(parents=True, exist_ok=True)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    env = dict(os.environ)

    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        full_wav = td_path / "ref_full.wav"
        sep_dir = td_path / "separated"

        subprocess.run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(src), "-vn", "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
                str(full_wav),
            ],
            check=True,
        )
        subprocess.run(
            [
                sys.executable, "-m", "demucs",
                "--two-stems=vocals", "-n", "htdemucs", "--device", device,
                "-o", str(sep_dir), str(full_wav),
            ],
            check=True,
            env=env,
        )

        no_vocals = sep_dir / "htdemucs" / "ref_full" / "no_vocals.wav"
        assert no_vocals.exists(), f"Demucs output missing: {no_vocals}"
        shutil.copy2(no_vocals, dst)

    bgm, sr = sf.read(str(dst), dtype="float32")
    rms = float(np.sqrt(np.mean(bgm ** 2)))
    print(f"Saved clean instrumental BGM -> {dst} | sr={sr}Hz | dur={len(bgm)/sr:.2f}s | rms={rms:.4f}")


if __name__ == "__main__":
    main()
