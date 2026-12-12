# -*- coding: utf-8 -*-
"""Unified stage runner for the douyin-rod-explainer skill pipeline."""

import argparse
import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
PYTHON_EXE = sys.executable


def run_cmd(cmd: list[str]):
    print(f"\n>>> Running: {' '.join(cmd)}")
    res = subprocess.run(cmd)
    if res.returncode != 0:
        sys.exit(res.returncode)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", help="Project folder containing project_spec.json")
    parser.add_argument(
        "--stage",
        required=True,
        choices=["check", "tts", "html", "qa", "mix", "render", "mux", "all"],
        help="Pipeline stage to execute",
    )
    parser.add_argument("--engine", default="auto", choices=["auto", "breeze", "edge"], help="TTS backend")
    parser.add_argument("--fps", type=int, default=60, help="Target render FPS (default: 60)")
    parser.add_argument("--tempo", type=float, default=1.20, help="Voice speedup factor (default: 1.20)")
    parser.add_argument("--force", action="store_true", help="Force re-synthesis of TTS WAVs")
    args = parser.parse_args()

    if args.stage == "check":
        run_cmd([PYTHON_EXE, str(SCRIPTS_DIR / "bootstrap.py")])
        return

    assert args.project, "--project is required for all stages except --stage check"
    proj_path = Path(args.project).resolve()
    proj = str(proj_path)
    stages = ["tts", "html", "qa", "mix", "render", "mux"] if args.stage == "all" else [args.stage]

    for st in stages:
        if st == "tts":
            cmd = [
                PYTHON_EXE, str(SCRIPTS_DIR / "generate_tts_breeze.py"),
                "--project", proj, "--engine", args.engine, "--tempo", str(args.tempo),
            ]
            if args.force:
                cmd.append("--force")
            run_cmd(cmd)
        elif st == "html":
            build_script = proj_path / "build_html.py"
            assert build_script.exists(), f"Missing project-specific {build_script}"
            run_cmd([PYTHON_EXE, str(build_script), "--project", proj])
        elif st == "qa":
            run_cmd([PYTHON_EXE, str(SCRIPTS_DIR / "render_qa_frames.py"), "--project", proj])
        elif st == "mix":
            run_cmd([PYTHON_EXE, str(SCRIPTS_DIR / "mix_audio.py"), "--project", proj])
        elif st == "render":
            run_cmd([PYTHON_EXE, str(SCRIPTS_DIR / "render_video.py"), "--project", proj, "--render", "--fps", str(args.fps)])
        elif st == "mux":
            run_cmd([PYTHON_EXE, str(SCRIPTS_DIR / "mux_and_verify.py"), "--project", proj])


if __name__ == "__main__":
    main()
