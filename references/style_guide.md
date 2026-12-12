# `ROD.每日一期` Visual Style Guide & Engineering Rules

## 1. Canvas & Video Spec
- **Resolution**: `1440 × 1080` (4:3 horizontal Douyin format)
- **Frame Rate**: `60 fps`, `H.264`, `yuv420p`, `crf=17`, `+faststart`, `AAC 44100 Hz` stereo `192 kbps`
- **Target Duration**: `40–50 seconds` (14–18 crisp beats, ~6.2–7.0 spoken chars/sec)

## 2. Color & Typography Tokens
- **Stage Background (Butter-Cream Dotted Paper)**:
  `background-color: #FAF0CA; background-image: radial-gradient(#DFD19E 1.8px, transparent 1.8px); background-size: 28px 28px;`
- **Top-Left Brand Badge (Always Visible)**:
  Solid `#141414` pill, `#FFFFFF` `24px` `font-weight: 800`, `top: 26px; left: 30px; padding: 8px 20px; border-radius: 10px; z-index: 950;` reading **`ROD.每日一期`**.
- **Signature Accent Colors**:
  - Emerald Green (highlights, focus glow, active KPI): `#0E9F6E` / `#10B981`
  - Callout Yellow (banners, prompt bar, selection border): `#FACC15`
  - Dark GitHub / Terminal Surface: `#0D1117` (topbar `#161B22`, border `#30363D`)
  - Pure Card White: `#FFFFFF` (`border: 1.5px solid #E2E8F0`, `border-radius: 22px`, soft slate shadow)
- **Typography**: `"PingFang SC", "Microsoft YaHei", "Noto Sans SC", "Segoe UI", system-ui, sans-serif`

## 3. Burned-In Subtitles
- **Position**: Bottom-center (`bottom: 30px`, `z-index: 960`)
- **Pill Styling**: `background: #FFFFFF; border: 3px solid #1E293B; border-radius: 16px; padding: 9px 28px; box-shadow: 0 8px 22px rgba(15,23,42,0.12);`
- **Text**: `34px`, `font-weight: 800`, `#111827`, `white-space: nowrap`, **8–16 Chinese characters** per beat.
- **Keyword Highlight**: Wrap `beat.highlights[]` substrings in `<span style="color:#0E9F6E">...</span>`. Keep `sub_text` plain text in `project_spec.json` so `.srt` export stays clean.

## 4. Audio & Pacing Rules
- **TTS**: Local `Breeze-TTS-2` (`cfg_scale=3.5`, `seed=41`) cloned from `assets/ref_seed41.wav`, pitch-preservingly sped up via `ffmpeg` (`tempo=1.20`), trimmed (`-40 dB`), peak-normalized to `0.86`, mixed at `0.94` gain.
- **Beat Padding**: `0.12s` intro lead-in, `0.05s` between beats inside a scene, `0.15s` at scene cuts, `0.90s` outro tail.
- **BGM**: Bundled `assets/author_bgm.wav` (Demucs `htdemucs` vocal-stripped instrumental) seamlessly crossfade-looped (`1.0s` crossfade) at **`0.022` RMS**.
- **UI SFX**: Soft whoosh (`0.18s`) at scene transitions, crisp mechanical click (`0.045s`) at beat advances/focus steps/drag drops, bright ding (`0.36s`) on intro, Star pop, DM reply, and follow CTA.

## 5. Anti-Overlap & Pixel-Exact Framing Checklist
1. **No guessed boxes over `object-fit: cover` screenshots**: Build dock cards, control drawers, and icon grids as real HTML/CSS elements so focus borders attach directly to the card DOM (`0.0px` error).
2. **Symmetric wipe clipping**: Put before-state badges inside `.s1-before-wrap` clipped by `inset(0 (100-pct)% 0 0)` and after-state badges inside `.s1-after-wrap` clipped by `inset(0 0 0 pct%)` so badges never collide across the moving divider.
3. **Protect clock & corner HUD zones**: Never float badges over top-left TV clocks or bottom-left photo corners; zoom aerial stock slightly (`scale >= 1.18`) when needed to crop corner watermarks.
4. **Fixed `16:9` mini previews**: Use explicit `aspect-ratio` / fixed height for miniature TV cards (e.g., DM split card) so clocks and dock tiles are never horizontally sliced.
5. **Single-line KPIs**: Add `white-space: nowrap` and test font sizing on multi-brand chips (`小米·TCL·创维·索尼`).
