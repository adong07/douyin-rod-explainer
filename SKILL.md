---
name: douyin-rod-explainer
description: >-
  Produces 4:3 (1440x1080, 60fps) Chinese-localized Douyin tech and open-source explainer videos
  in the ROD.每日一期 / AI智能体 warm cream dotted-grid style, featuring local Breeze-TTS-2
  voiceover (CFG 3.5, Seed 41, 1.20x tempo) with automatic edge-tts fallback, Demucs-separated
  author BGM, pixel-exact native DOM interactive UI animations, 私信我发你 DM conversion flow,
  and all-beat visual QA. Use whenever the user asks to create a Douyin explainer video for a
  GitHub repository, software tool, or app in this ROD.每日一期 / cream-grid style.
---

# Douyin `ROD.每日一期` Explainer (`AI智能体` 同款 60fps 全动态剪辑)

A complete, deterministic, cross-platform pipeline for turning any GitHub repository, desktop app, or mobile/TV utility into a **1440×1080 (4:3) 60fps** Chinese-localized Douyin explainer video matching the `ROD.每日一期` / `AI智能体` visual and pacing style.

## Core Principles

1. **Concise High-Retention Pacing (40–50s)**: Hook viewers in the first 3 seconds with a natural, conversational pain-point contrast (avoid stiff AI-sounding phrasing or long CLI walls). Target ~250–300 spoken Chinese characters at `1.20x` tempo (~45–50s total).
2. **Full Simplified Chinese UI**: Localize all GitHub repo cards, tabs, buttons, KPIs, and subtitles into clean Simplified Chinese. Keep only searchable project slugs (`owner/repo`) and recognizable product names (`Apple TV`, `Switch`).
3. **Zero-Offset Native DOM Rule**: Never overlay guessed highlight rectangles onto `object-fit: cover` screenshots. Build interactive app docks, control panels, and synced grids in native HTML/CSS so focus borders wrap exact DOM cards with `0.0px` error, and clip before/after wipes symmetrically on matching layers.
4. **All-Beat Visual QA Gate**: Always render mid-beat and late-beat keyframes (`--stage qa`) across **every** beat and visually inspect them before running the 60fps MP4 render.
5. **Consistent Brand & Conversion**: Persistent top-left `#141414` badge **`ROD.每日一期`**, interactive **`私信我发你`** DM demo, and **`ROD.`** follow card (`assets/rod_avatar.png`).

## Environment & Bundled Assets

- Run environment check / auto-install Python deps anytime from the skill root:
  ```bash
  python scripts/bootstrap.py --install
  ```
- **Requirements**: Python 3.10+, `ffmpeg` / `ffprobe` on `PATH`, and Chrome / Chromium / Edge (auto-detected by `scripts/_common.py`, or override via `CHROME_EXE`).
- **TTS Engine (`--engine auto`)**:
  - Uses local `Breeze-TTS-2` (`http://127.0.0.1:8080`, `cfg_scale=3.5`, `seed=41`, `tempo=1.20`) cloned from bundled `assets/ref_seed41.wav` (`REF_TEXT = "你好，这是每期实用开源神器分享，声音清晰，自然流畅。"`).
  - Automatically falls back to `edge-tts` (`zh-CN-XiaoxiaoNeural`) if `Breeze-TTS-2` is offline.
- **Bundled Skill Assets** (`assets/`):
  - `rod_avatar.png` — circular `ROD.` creator avatar
  - `author_bgm.wav` — clean `Demucs htdemucs` instrumental BGM
  - `ref_seed41.wav` — locked `Breeze-TTS-2` (`cfg=3.5, seed=41`) voice clone reference
  - Need a new reference BGM from another video? Run `python scripts/extract_bgm.py --input <video.mp4> --output <out.wav>`.

## Step-by-Step Workflow

### 1. Gather Project Facts & Official Assets
1. Fetch the target repository's `README` / website / release version / star count.
2. Create `<project>/` with `assets/`, `audio/`, `preview_frames/`, `preview_frames_qa/`, `output/`.
3. Copy `<skill>/assets/rod_avatar.png` (plus official screenshots/icons) into `<project>/assets/` and inspect screenshots visually.

### 2. Author `<project>/project_spec.json` & `<project>/build_html.py`
Follow [style_guide.md](./references/style_guide.md) and [scene_templates.md](./references/scene_templates.md), referencing [aerial_tv_spec.json](./examples/aerial_tv_spec.json) and [aerial_tv_build_html.py](./examples/aerial_tv_build_html.py):
- Keep `sub_text` plain Simplified Chinese (**8–16 characters**, no HTML tags) and list exact emphasized substrings in `highlights: [...]` for emerald green (`#0E9F6E`) styling inside the bottom white-bordered subtitle pill.
- Ensure `<project>/build_html.py` compiles `project_spec.json` + `timeline.json` into deterministic `<project>/video.html` driven by `window.__setVideoTime(t)` and sets `window.__videoReady = true` after all `<img>` tags finish loading.

### 3. Synthesize Snappy Voiceover (`tts`)
```bash
python "<skill>/scripts/run_pipeline.py" --project "<project>" --stage tts --force
```

### 4. Build HTML & Run All-Beat Visual QA (`html` + `qa`)
```bash
python "<skill>/scripts/run_pipeline.py" --project "<project>" --stage html
python "<skill>/scripts/run_pipeline.py" --project "<project>" --stage qa
```
Inspect the generated PNGs in `<project>/preview_frames_qa/`:
- Confirm `1440×1080` `#FAF0CA` dotted-grid canvas, persistent `ROD.每日一期` top-left badge, and crisp bottom white-bordered subtitle pill.
- Confirm zero misaligned focus boxes, zero text overlapping clocks/corners, and clean mid/late interactive states.

### 5. Mix Author BGM, Render 60fps Video, Mux & Verify (`mix` + `render` + `mux`)
```bash
python "<skill>/scripts/run_pipeline.py" --project "<project>" --stage mix
python "<skill>/scripts/run_pipeline.py" --project "<project>" --stage render --fps 60
python "<skill>/scripts/run_pipeline.py" --project "<project>" --stage mux
```
Inspect the 4 extracted `verify_mp4_*.png` frames in `<project>/preview_frames/` before delivering `<project>/output/<slug>.mp4`, `<project>/output/<slug>.srt`, and `<project>/output/douyin_caption.txt`.
