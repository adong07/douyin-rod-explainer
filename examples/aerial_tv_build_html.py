# -*- coding: utf-8 -*-
"""Compile project_spec.json + timeline.json into 60fps deterministic 1440x1080 video.html (ROD.每日一期 / AI智能体 style)."""

import argparse
import html
import json
from pathlib import Path


def render_highlighted_sub(text: str, highlights: list[str]) -> str:
    if not highlights:
        return html.escape(text)
    ranges: list[tuple[int, int]] = []
    for sub in highlights:
        if not sub:
            continue
        start = text.find(sub)
        if start != -1:
            ranges.append((start, start + len(sub)))
    if not ranges:
        return html.escape(text)
    ranges.sort()
    merged: list[tuple[int, int]] = []
    for s, e in ranges:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))
    parts: list[str] = []
    pos = 0
    for s, e in merged:
        if s > pos:
            parts.append(html.escape(text[pos:s]))
        parts.append(f'<span class="sub-hl">{html.escape(text[s:e])}</span>')
        pos = e
    if pos < len(text):
        parts.append(html.escape(text[pos:]))
    return "".join(parts)


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=1440, height=1080, initial-scale=1.0" />
<title>__TITLE__</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: 1440px;
    height: 1080px;
    overflow: hidden;
    font-family: "PingFang SC", "Microsoft YaHei", "Noto Sans SC", "Segoe UI", system-ui, sans-serif;
    background-color: #FAF0CA;
    color: #111827;
    -webkit-font-smoothing: antialiased;
  }
  .stage {
    position: relative;
    width: 1440px;
    height: 1080px;
    overflow: hidden;
    background-color: #FAF0CA;
    background-image: radial-gradient(#DFD19E 1.8px, transparent 1.8px);
    background-size: 28px 28px;
  }

  /* Persistent top-left ROD.每日一期 badge */
  .rod-badge {
    position: absolute;
    top: 26px;
    left: 30px;
    padding: 8px 20px;
    border-radius: 10px;
    background: #141414;
    color: #FFFFFF;
    font-size: 24px;
    font-weight: 800;
    letter-spacing: 0.4px;
    box-shadow: 0 6px 16px rgba(0, 0, 0, 0.16);
    z-index: 950;
  }

  /* Burned-in white pill subtitle with emerald highlight */
  .subtitle-wrap {
    position: absolute;
    bottom: 30px;
    left: 60px;
    right: 60px;
    display: flex;
    justify-content: center;
    align-items: center;
    pointer-events: none;
    z-index: 960;
  }
  .subtitle-pill {
    display: inline-block;
    background: #FFFFFF;
    border: 3px solid #1E293B;
    border-radius: 16px;
    padding: 9px 28px;
    font-size: 34px;
    font-weight: 800;
    line-height: 1.3;
    color: #111827;
    white-space: nowrap;
    box-shadow: 0 8px 22px rgba(15, 23, 42, 0.12);
  }
  .sub-hl { color: #0E9F6E; }

  .scene {
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    opacity: 0;
    pointer-events: none;
    padding: 72px 42px 104px;
  }

  /* ============== SCENE 1: Hook Before/After Compare ============== */
  .s1-title {
    font-size: 56px;
    font-weight: 900;
    color: #111827;
    letter-spacing: -0.5px;
    margin-bottom: 22px;
    text-align: center;
  }
  .s1-title .em { color: #0E9F6E; }
  .s1-tv-card {
    position: relative;
    width: 1120px;
    height: 630px;
    border-radius: 22px;
    overflow: hidden;
    border: 4px solid #1F2937;
    box-shadow: 0 24px 60px rgba(24, 24, 27, 0.18);
    background: #0B0F17;
  }
  .s1-img {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
  }
  .s1-before-wrap {
    position: absolute;
    inset: 0;
    overflow: hidden;
  }
  .s1-after-wrap {
    position: absolute;
    inset: 0;
    overflow: hidden;
  }
  .s1-divider {
    position: absolute;
    top: 0;
    bottom: 0;
    width: 4px;
    background: #0E9F6E;
    box-shadow: 0 0 20px rgba(14, 159, 110, 0.9);
    z-index: 20;
  }
  .s1-handle {
    position: absolute;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    width: 56px;
    height: 56px;
    border-radius: 50%;
    background: #0E9F6E;
    border: 3px solid #FFFFFF;
    color: #FFFFFF;
    font-size: 20px;
    font-weight: 900;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
  }
  .s1-warn-chip {
    position: absolute;
    padding: 8px 16px;
    border-radius: 999px;
    background: rgba(220, 38, 38, 0.94);
    border: 2px solid rgba(255,255,255,0.45);
    color: #FFFFFF;
    font-size: 19px;
    font-weight: 800;
    z-index: 15;
    box-shadow: 0 8px 18px rgba(0,0,0,0.32);
  }
  .s1-clean-chips {
    position: absolute;
    top: 22px;
    right: 22px;
    display: flex;
    gap: 10px;
    z-index: 15;
  }
  .s1-clean-chip {
    padding: 8px 16px;
    border-radius: 999px;
    background: rgba(14, 159, 110, 0.95);
    border: 2px solid rgba(255,255,255,0.55);
    color: #FFFFFF;
    font-size: 19px;
    font-weight: 800;
    box-shadow: 0 8px 18px rgba(0,0,0,0.28);
  }
  .s1-banner {
    position: absolute;
    left: 0;
    right: 0;
    top: 50%;
    transform: translateY(-50%);
    background: rgba(15, 23, 42, 0.80);
    backdrop-filter: blur(6px);
    padding: 22px 32px;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 20px;
    z-index: 30;
    border-top: 2px solid rgba(255,255,255,0.18);
    border-bottom: 2px solid rgba(255,255,255,0.18);
  }
  .s1-banner-text { font-size: 52px; font-weight: 900; color: #FFFFFF; letter-spacing: 1px; }
  .s1-banner-pill {
    background: #FACC15;
    color: #111827;
    font-size: 38px;
    font-weight: 900;
    padding: 8px 24px;
    border-radius: 14px;
  }

  /* ============== SCENE 2: GitHub Dark Repo Card ============== */
  .gh-card {
    width: 1140px;
    height: 690px;
    border-radius: 20px;
    background: #0D1117;
    border: 1.5px solid #30363D;
    box-shadow: 0 24px 60px rgba(0, 0, 0, 0.24);
    color: #E6EDF3;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    position: relative;
  }
  .gh-topbar {
    background: #161B22;
    border-bottom: 1px solid #30363D;
    padding: 16px 26px;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .gh-repo-id { display: flex; align-items: center; gap: 12px; font-size: 22px; font-weight: 700; }
  .gh-slug { color: #58A6FF; font-family: "Cascadia Code", "Consolas", monospace; }
  .gh-pub { font-size: 14px; color: #8B949E; border: 1px solid #30363D; border-radius: 999px; padding: 3px 12px; }
  .gh-metrics { display: flex; align-items: center; gap: 12px; }
  .gh-stat-pill {
    display: flex;
    align-items: center;
    gap: 8px;
    background: #21262D;
    border: 1.5px solid #30363D;
    border-radius: 10px;
    padding: 7px 14px;
    font-size: 17px;
    font-weight: 700;
    color: #E6EDF3;
  }
  .gh-stat-pill.star-hot {
    border-color: #10B981;
    background: rgba(16, 185, 129, 0.18);
    box-shadow: 0 0 0 4px rgba(16, 185, 129, 0.26);
  }
  .gh-stat-num { background: #30363D; padding: 2px 9px; border-radius: 999px; font-size: 15px; color: #FACC15; }
  .gh-star-callout {
    position: absolute;
    top: 72px;
    right: 26px;
    background: #10B981;
    color: #FFFFFF;
    font-size: 22px;
    font-weight: 900;
    padding: 10px 20px;
    border-radius: 12px;
    box-shadow: 0 12px 28px rgba(16, 185, 129, 0.42);
    z-index: 40;
  }
  .gh-body {
    flex: 1;
    display: grid;
    grid-template-columns: 1.6fr 1fr;
    gap: 24px;
    padding: 24px 26px;
  }
  .gh-main { display: flex; flex-direction: column; gap: 16px; }
  .gh-files { border: 1px solid #30363D; border-radius: 12px; overflow: hidden; background: #0D1117; }
  .gh-file-row { display: flex; justify-content: space-between; padding: 10px 16px; border-bottom: 1px solid #21262D; font-size: 16px; }
  .gh-file-row:last-child { border-bottom: none; }
  .gh-file-name { color: #E6EDF3; font-weight: 600; }
  .gh-file-msg { color: #8B949E; }
  .gh-readme {
    flex: 1;
    border: 1px solid #30363D;
    border-radius: 12px;
    padding: 22px 24px;
    background: #161B22;
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 14px;
  }
  .gh-readme-head { display: flex; align-items: center; gap: 18px; }
  .gh-readme-head img { width: 68px; height: 68px; border-radius: 16px; }
  .gh-readme-title { font-size: 38px; font-weight: 900; color: #FFFFFF; }
  .gh-readme-sub { font-size: 20px; color: #9CA3AF; margin-top: 2px; }
  .gh-badges { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 6px; }
  .gh-badge-g {
    background: rgba(16, 185, 129, 0.16);
    border: 1.5px solid #10B981;
    color: #34D399;
    padding: 7px 14px;
    border-radius: 10px;
    font-size: 17px;
    font-weight: 800;
  }
  .gh-badge-y {
    background: rgba(250, 204, 21, 0.14);
    border: 1.5px solid #FACC15;
    color: #FDE047;
    padding: 7px 14px;
    border-radius: 10px;
    font-size: 17px;
    font-weight: 800;
  }
  .gh-side {
    display: flex;
    flex-direction: column;
    gap: 15px;
    border: 2px solid transparent;
    border-radius: 16px;
    padding: 18px;
    background: rgba(22, 27, 34, 0.65);
  }
  .gh-side.hot {
    border-color: #10B981;
    box-shadow: 0 0 0 4px rgba(16, 185, 129, 0.18);
  }
  .gh-side-h { font-size: 20px; font-weight: 800; color: #FFFFFF; }
  .gh-side-p { font-size: 17px; line-height: 1.55; color: #9CA3AF; }
  .gh-rel-box {
    background: #161B22;
    border: 1px solid #30363D;
    border-radius: 12px;
    padding: 12px 16px;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }
  .gh-rel-tag { background: #0E9F6E; color: #FFFFFF; font-size: 14px; font-weight: 800; padding: 3px 10px; border-radius: 999px; }
  .gh-brands { display: flex; flex-wrap: wrap; gap: 10px; }
  .gh-brand-chip {
    padding: 8px 14px;
    border-radius: 10px;
    background: #21262D;
    border: 1.5px solid #30363D;
    font-size: 17px;
    font-weight: 800;
    color: #D1D5DB;
  }
  .gh-brand-chip.lit {
    background: rgba(14, 159, 110, 0.25);
    border-color: #10B981;
    color: #FFFFFF;
    box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.22);
  }

  /* ============== SCENE 3: Giant 114 Aerial Callout ============== */
  .s3-row {
    width: 1160px;
    height: 690px;
    display: flex;
    gap: 24px;
    align-items: stretch;
  }
  .s3-left-card {
    flex: 1.85;
    background: #0F172A;
    border-radius: 22px;
    border: 2px solid #1E293B;
    box-shadow: 0 24px 60px rgba(15, 23, 42, 0.18);
    padding: 20px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  .s3-aer-box {
    position: relative;
    flex: 1;
    border-radius: 16px;
    overflow: hidden;
    border: 2px solid #334155;
  }
  .s3-aer-box img {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
  }
  .s3-aer-hud {
    position: absolute;
    left: 10px;
    right: 10px;
    bottom: 10px;
    background: rgba(15, 23, 42, 0.78);
    backdrop-filter: blur(12px);
    border: 1px solid rgba(255,255,255,0.2);
    border-radius: 12px;
    padding: 12px 18px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    color: #FFFFFF;
  }
  .s3-aer-prog {
    width: 180px;
    height: 7px;
    border-radius: 999px;
    background: rgba(255,255,255,0.25);
    overflow: hidden;
  }
  .s3-aer-prog-fill {
    height: 100%;
    background: #10B981;
    border-radius: 999px;
  }
  .s3-feat-list {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
  }
  .s3-feat-item {
    background: #1E293B;
    border-radius: 12px;
    padding: 12px 14px;
    color: #F8FAFC;
    font-size: 17px;
    font-weight: 800;
    border-bottom: 3.5px solid #10B981;
    text-align: center;
  }
  .s3-right-card {
    flex: 1;
    background: #FFFFFF;
    border-radius: 22px;
    border: 2px solid #E2E8F0;
    box-shadow: 0 24px 60px rgba(15, 23, 42, 0.14);
    padding: 36px 28px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    gap: 14px;
  }
  .s3-big-num {
    font-size: 148px;
    font-weight: 900;
    line-height: 0.95;
    color: #0E9F6E;
    letter-spacing: -4px;
  }
  .s3-big-unit { font-size: 32px; font-weight: 900; color: #111827; margin-top: 4px; }
  .s3-big-desc { font-size: 20px; font-weight: 600; color: #64748B; line-height: 1.5; }
  .s3-free-pill {
    margin-top: 8px;
    background: #FACC15;
    color: #111827;
    font-size: 20px;
    font-weight: 900;
    padding: 9px 24px;
    border-radius: 999px;
  }

  /* ============== SCENE 4: 100% Native Pixel-Exact Apple TV Desktop ============== */
  .s4-win {
    width: 1180px;
    height: 760px;
    background: #FFFFFF;
    border-radius: 22px;
    border: 1.5px solid #E2E8F0;
    box-shadow: 0 22px 56px rgba(15, 23, 42, 0.13);
    padding: 18px 24px;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .s4-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 10px;
    border-bottom: 1.5px solid #F1F5F9;
  }
  .s4-brand { display: flex; align-items: center; gap: 12px; font-size: 22px; font-weight: 800; color: #111827; }
  .s4-brand img { width: 36px; height: 36px; border-radius: 9px; }
  .s4-ver {
    font-size: 14px;
    font-weight: 700;
    color: #0E9F6E;
    background: #ECFDF5;
    border: 1px solid #A7F3D0;
    padding: 4px 12px;
    border-radius: 999px;
  }
  .s4-tabs { display: flex; gap: 10px; }
  .s4-tab {
    padding: 8px 18px;
    border-radius: 10px;
    font-size: 17px;
    font-weight: 800;
    color: #64748B;
    background: #F8FAFC;
    border: 1.5px solid #E2E8F0;
  }
  .s4-tab.active { color: #FFFFFF; background: #141414; border-color: #141414; }
  .s4-tv-stage {
    position: relative;
    flex: 1;
    border-radius: 18px;
    overflow: hidden;
    background: #0B1220;
    border: 2.5px solid #1E293B;
  }
  .s4-backdrop {
    position: absolute;
    inset: -20px;
    width: calc(100% + 40px);
    height: calc(100% + 40px);
    object-fit: cover;
    filter: brightness(0.88);
  }
  .s4-clock {
    position: absolute;
    top: 28px;
    left: 38px;
    color: #FFFFFF;
    text-shadow: 0 4px 16px rgba(0,0,0,0.45);
    z-index: 10;
  }
  .s4-clock-date { font-size: 19px; font-weight: 600; opacity: 0.92; }
  .s4-clock-time { font-size: 84px; font-weight: 800; line-height: 0.95; margin-top: 4px; letter-spacing: -2px; }
  .s4-clock-weather { font-size: 17px; font-weight: 600; opacity: 0.88; margin-top: 8px; }
  .s4-status-pill {
    position: absolute;
    top: 26px;
    right: 28px;
    background: rgba(14, 159, 110, 0.94);
    border: 2px solid rgba(255,255,255,0.4);
    color: #FFFFFF;
    font-size: 18px;
    font-weight: 800;
    padding: 9px 18px;
    border-radius: 999px;
    box-shadow: 0 10px 24px rgba(0,0,0,0.3);
    z-index: 15;
  }

  /* Native Frosted-Glass Dock & Exact Card Focus */
  .tv-dock {
    position: absolute;
    left: 34px;
    right: 34px;
    bottom: 24px;
    height: 146px;
    border-radius: 26px;
    background: rgba(255, 255, 255, 0.16);
    backdrop-filter: blur(22px);
    border: 1.5px solid rgba(255, 255, 255, 0.30);
    padding: 16px 22px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 18px;
    z-index: 12;
  }
  .tv-dock-card {
    position: relative;
    flex: 1;
    height: 112px;
    border-radius: 16px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 6px;
    color: #FFFFFF;
    font-weight: 900;
    box-shadow: 0 8px 20px rgba(0,0,0,0.28);
    border: 3px solid rgba(255,255,255,0.18);
    overflow: hidden;
  }
  .tv-dock-card.focused {
    border: 4px solid #FACC15;
    box-shadow: 0 0 0 6px rgba(14, 159, 110, 0.45), 0 18px 34px rgba(0, 0, 0, 0.48);
    z-index: 20;
  }
  .tv-dock-sel {
    position: absolute;
    top: 6px;
    right: 6px;
    background: #FACC15;
    color: #111827;
    font-size: 11px;
    font-weight: 900;
    padding: 2px 8px;
    border-radius: 999px;
    opacity: 0;
  }
  .tv-dock-card.focused .tv-dock-sel { opacity: 1; }
  .tv-card-sheen {
    position: absolute;
    inset: 0;
    background: linear-gradient(120deg, transparent 20%, rgba(255,255,255,0.32) 50%, transparent 80%);
    pointer-events: none;
    opacity: 0;
  }
  .tv-dock-icon { font-size: 28px; line-height: 1; }
  .tv-dock-name { font-size: 18px; font-weight: 800; }

  /* Native Sliding Apple TV Control Center */
  .tv-cc {
    position: absolute;
    top: 18px;
    right: 22px;
    width: 344px;
    height: 368px;
    border-radius: 22px;
    background: rgba(24, 24, 27, 0.80);
    backdrop-filter: blur(28px);
    border: 1.5px solid rgba(255, 255, 255, 0.24);
    padding: 18px 20px;
    color: #FFFFFF;
    display: flex;
    flex-direction: column;
    gap: 14px;
    box-shadow: 0 24px 48px rgba(0, 0, 0, 0.45);
    z-index: 30;
  }
  .cc-top { display: flex; justify-content: space-between; align-items: baseline; }
  .cc-time { font-size: 32px; font-weight: 800; }
  .cc-date { font-size: 14px; color: #CBD5E1; }
  .cc-btns { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; text-align: center; }
  .cc-btn { display: flex; flex-direction: column; align-items: center; gap: 6px; font-size: 13px; font-weight: 700; color: #E2E8F0; }
  .cc-circle {
    width: 54px;
    height: 54px;
    border-radius: 50%;
    background: rgba(255,255,255,0.14);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 22px;
  }
  .cc-circle.lit { background: #FFFFFF; color: #111827; box-shadow: 0 0 0 4px rgba(16, 185, 129, 0.45); }
  .cc-slider-row {
    background: rgba(255,255,255,0.12);
    border-radius: 14px;
    padding: 10px 14px;
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .cc-track { flex: 1; height: 8px; border-radius: 999px; background: rgba(255,255,255,0.22); position: relative; overflow: hidden; }
  .cc-fill { height: 100%; background: #FFFFFF; border-radius: 999px; }
  .cc-val { font-size: 15px; font-weight: 800; width: 28px; text-align: right; }
  .cc-foot { margin-top: auto; display: flex; justify-content: space-between; font-size: 13px; color: #A7F3D0; font-weight: 700; }

  .s4-kpi-row {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 14px;
    height: 118px;
  }
  .s4-kpi {
    background: #F8FAFC;
    border: 1.5px solid #E2E8F0;
    border-radius: 14px;
    padding: 13px 18px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .s4-kpi.green { background: #0E9F6E; border-color: #0E9F6E; color: #FFFFFF; }
  .s4-kpi-label { font-size: 15px; font-weight: 700; color: #64748B; }
  .s4-kpi.green .s4-kpi-label { color: #D1FAE5; }
  .s4-kpi-val { font-size: 26px; font-weight: 900; color: #111827; white-space: nowrap; }
  .s4-kpi.green .s4-kpi-val { font-size: 36px; color: #FFFFFF; }
  .s4-kpi-sub { font-size: 14px; font-weight: 700; color: #0E9F6E; }
  .s4-kpi.green .s4-kpi-sub { color: #ECFDF5; }

  /* ============== SCENE 5: Live Synced Phone Drag-and-Drop ============== */
  .s5-layout { width: 1200px; height: 740px; display: flex; gap: 24px; align-items: stretch; }
  .s5-tv-win {
    flex: 1.65;
    background: #FFFFFF;
    border-radius: 22px;
    border: 1.5px solid #E2E8F0;
    box-shadow: 0 22px 54px rgba(15, 23, 42, 0.12);
    padding: 18px 20px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .win-bar { display: flex; align-items: center; justify-content: space-between; font-size: 19px; font-weight: 800; color: #111827; }
  .sync-toast {
    background: #ECFDF5;
    border: 1.5px solid #10B981;
    color: #065F46;
    font-size: 15px;
    font-weight: 800;
    padding: 6px 14px;
    border-radius: 10px;
  }
  .s5-tv-stage {
    position: relative;
    flex: 1;
    border-radius: 16px;
    overflow: hidden;
    background: linear-gradient(145deg, #1E293B, #0F172A);
    border: 2px solid #1E293B;
  }
  .s5-tv-bg {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
    filter: blur(18px) brightness(0.45);
    transform: scale(1.1);
  }
  .s5-tv-tile {
    position: absolute;
    width: 204px;
    height: 158px;
    border-radius: 18px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 10px;
    color: #FFFFFF;
    box-shadow: 0 12px 26px rgba(0,0,0,0.35);
    border: 2.5px solid rgba(255,255,255,0.22);
  }
  .s5-tv-tile.swapped { border-color: #10B981; box-shadow: 0 0 0 5px rgba(16, 185, 129, 0.35), 0 16px 30px rgba(0,0,0,0.45); }
  .s5-tv-badge-pop {
    position: absolute;
    bottom: 18px;
    left: 20px;
    right: 20px;
    background: rgba(15, 23, 42, 0.88);
    border: 2px solid #10B981;
    border-radius: 14px;
    padding: 13px 18px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    color: #FFFFFF;
    font-size: 18px;
    font-weight: 800;
    z-index: 20;
  }
  .s5-phone-win {
    flex: 1;
    background: #FFFFFF;
    border-radius: 22px;
    border: 2px solid #1E293B;
    box-shadow: 0 22px 54px rgba(15, 23, 42, 0.15);
    padding: 18px 20px;
    display: flex;
    flex-direction: column;
    gap: 12px;
    position: relative;
  }
  .s5-phone-canvas {
    position: relative;
    flex: 1;
    background: #F8FAFC;
    border-radius: 16px;
    border: 1.5px solid #E2E8F0;
  }
  .s5-p-tile {
    position: absolute;
    width: 174px;
    height: 204px;
    border-radius: 14px;
    border: 2px solid #E2E8F0;
    background: #FFFFFF;
    padding: 14px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: 0 4px 12px rgba(15, 23, 42, 0.06);
  }
  .s5-p-tile.active {
    border-color: #0E9F6E;
    background: #ECFDF5;
    box-shadow: 0 0 0 3px rgba(14, 159, 110, 0.22);
  }
  .s5-p-tile.dragging {
    border-color: #F59E0B;
    box-shadow: 0 22px 42px rgba(15, 23, 42, 0.26);
    z-index: 40;
  }
  .s5-p-icon {
    width: 78px;
    height: 48px;
    border-radius: 10px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: #FFFFFF;
    font-size: 19px;
    font-weight: 900;
  }
  .s5-p-name { font-size: 19px; font-weight: 900; color: #111827; }
  .s5-p-tag { font-size: 13px; font-weight: 700; color: #0E9F6E; }
  .s5-toggle-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    background: #F8FAFC;
    border: 1.5px solid #E2E8F0;
    border-radius: 12px;
    padding: 10px 14px;
    font-size: 16px;
    font-weight: 800;
  }
  .s5-switch { width: 52px; height: 28px; border-radius: 999px; background: #CBD5E1; position: relative; }
  .s5-switch.on { background: #0E9F6E; }
  .s5-switch-knob {
    width: 22px;
    height: 22px;
    border-radius: 50%;
    background: #FFFFFF;
    position: absolute;
    top: 3px;
    left: 3px;
    box-shadow: 0 2px 6px rgba(0,0,0,0.2);
  }
  .s5-dark-footer {
    background: #141414;
    color: #FFFFFF;
    border-radius: 12px;
    padding: 12px 16px;
    text-align: center;
    font-size: 18px;
    font-weight: 800;
  }
  .s5-dark-footer span { color: #FACC15; }

  /* ============== SCENE 6: Easy Install + Yellow Typewriter Bar ============== */
  .s6-win {
    width: 1140px;
    height: 700px;
    background: #FFFFFF;
    border-radius: 22px;
    border: 1.5px solid #E2E8F0;
    box-shadow: 0 22px 54px rgba(15, 23, 42, 0.12);
    display: flex;
    overflow: hidden;
    position: relative;
  }
  .s6-side {
    width: 340px;
    background: #F8FAFC;
    border-right: 1.5px solid #E2E8F0;
    padding: 24px 22px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  .s6-side-title { font-size: 22px; font-weight: 900; color: #111827; display: flex; align-items: center; gap: 10px; }
  .s6-usb-card {
    background: #FFFFFF;
    border: 2px solid #E2E8F0;
    border-radius: 16px;
    padding: 18px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .s6-usb-card.hot { border-color: #0E9F6E; background: #ECFDF5; box-shadow: 0 8px 20px rgba(14, 159, 110, 0.16); }
  .s6-pill-y { align-self: flex-start; background: #FACC15; color: #111827; font-size: 14px; font-weight: 900; padding: 4px 12px; border-radius: 999px; }
  .s6-usb-step { display: flex; align-items: center; gap: 10px; font-size: 17px; font-weight: 700; color: #1F2937; }
  .s6-usb-num {
    width: 26px;
    height: 26px;
    border-radius: 8px;
    background: #141414;
    color: #FFFFFF;
    font-size: 14px;
    font-weight: 800;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }
  .s6-usb-num.done { background: #10B981; }
  .s6-restore-box {
    margin-top: auto;
    background: #FEF3C7;
    border: 1.5px solid #F59E0B;
    border-radius: 14px;
    padding: 14px 16px;
    font-size: 16px;
    font-weight: 800;
    color: #92400E;
    line-height: 1.45;
  }
  .s6-main { flex: 1; padding: 24px 30px; display: flex; flex-direction: column; gap: 14px; }
  .s6-main-head { display: flex; align-items: center; gap: 12px; font-size: 24px; font-weight: 900; color: #111827; }
  .s6-tag-g { background: #ECFDF5; border: 1px solid #A7F3D0; color: #0E9F6E; font-size: 15px; font-weight: 800; padding: 4px 12px; border-radius: 999px; }
  .s6-yellow-prompt {
    background: #FACC15;
    border: 2.5px solid #111827;
    border-radius: 16px;
    padding: 14px 18px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    box-shadow: 0 10px 24px rgba(250, 204, 21, 0.28);
  }
  .s6-yp-tag { background: #141414; color: #FFFFFF; font-size: 13px; font-weight: 800; padding: 4px 10px; border-radius: 8px; white-space: nowrap; }
  .s6-yp-text { flex: 1; font-size: 21px; font-weight: 900; color: #111827; }
  .s6-yp-send { background: #141414; color: #FACC15; font-size: 15px; font-weight: 900; padding: 7px 14px; border-radius: 10px; }
  .s6-step-list { display: flex; flex-direction: column; gap: 11px; }
  .s6-step-row {
    position: relative;
    overflow: hidden;
    display: flex;
    align-items: center;
    justify-content: space-between;
    background: #F8FAFC;
    border: 1.5px solid #E2E8F0;
    border-radius: 14px;
    padding: 13px 18px;
    font-size: 18px;
    font-weight: 700;
    color: #1E293B;
  }
  .s6-step-bar { position: absolute; left: 0; top: 0; bottom: 0; background: rgba(16, 185, 129, 0.10); z-index: 0; }
  .s6-step-left { position: relative; z-index: 1; display: flex; align-items: center; gap: 12px; }
  .s6-chk {
    width: 26px;
    height: 26px;
    border-radius: 50%;
    background: #CBD5E1;
    color: #FFFFFF;
    font-size: 15px;
    font-weight: 900;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }
  .s6-chk.ok { background: #10B981; }
  .s6-time { position: relative; z-index: 1; font-size: 16px; color: #64748B; font-weight: 700; }
  .s6-done-banner {
    margin-top: auto;
    background: #ECFDF5;
    border: 2px solid #0E9F6E;
    border-radius: 14px;
    padding: 15px 22px;
    font-size: 20px;
    font-weight: 900;
    color: #065F46;
    display: flex;
    align-items: center;
    gap: 12px;
  }

  /* ============== SCENE 7: Interactive DM Card -> ROD. Ending Card ============== */
  .s7-dm-wrap {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 72px 44px 104px;
  }
  .s7-dm-row { width: 1120px; height: 670px; display: flex; gap: 26px; align-items: stretch; }
  .s7-cover-card {
    flex: 1;
    background: #FFFFFF;
    border-radius: 22px;
    border: 2px solid #E2E8F0;
    box-shadow: 0 22px 54px rgba(15, 23, 42, 0.12);
    padding: 26px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  .s7-mini-badge { align-self: flex-start; background: #141414; color: #FFFFFF; font-size: 16px; font-weight: 800; padding: 6px 14px; border-radius: 8px; }
  .s7-cover-h { font-size: 38px; font-weight: 900; color: #111827; line-height: 1.2; }
  .s7-cover-h span { color: #0E9F6E; }
  .s7-cover-img { width: 100%; height: 266px; border-radius: 16px; overflow: hidden; border: 2px solid #E2E8F0; margin: auto 0; }
  .s7-cover-img img { width: 100%; height: 100%; object-fit: cover; object-position: center center; }
  .s7-cover-foot { font-size: 19px; font-weight: 800; color: #065F46; background: #ECFDF5; padding: 12px 16px; border-radius: 12px; text-align: center; }

  .s7-chat-card {
    flex: 1.15;
    background: #FFFFFF;
    border-radius: 22px;
    border: 2px solid #E2E8F0;
    box-shadow: 0 22px 54px rgba(15, 23, 42, 0.12);
    padding: 22px 24px;
    display: flex;
    flex-direction: column;
    gap: 16px;
    position: relative;
  }
  .s7-chat-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 12px;
    border-bottom: 1.5px solid #F1F5F9;
    font-size: 20px;
    font-weight: 900;
  }
  .s7-chat-body { flex: 1; display: flex; flex-direction: column; gap: 16px; padding-top: 8px; }
  .s7-msg-user {
    align-self: flex-end;
    background: #141414;
    color: #FFFFFF;
    font-size: 22px;
    font-weight: 800;
    padding: 12px 22px;
    border-radius: 18px 18px 4px 18px;
  }
  .s7-msg-rod { display: flex; gap: 12px; align-items: flex-start; }
  .s7-msg-rod img { width: 46px; height: 46px; border-radius: 50%; border: 2px solid #E2E8F0; flex-shrink: 0; }
  .s7-rod-bubble {
    background: #ECFDF5;
    border: 2px solid #10B981;
    border-radius: 4px 18px 18px 18px;
    padding: 14px 18px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .s7-rod-text { font-size: 20px; font-weight: 800; color: #065F46; }
  .s7-attach {
    background: #FFFFFF;
    border: 1.5px solid #A7F3D0;
    border-radius: 12px;
    padding: 10px 14px;
    font-size: 17px;
    font-weight: 800;
    color: #111827;
  }
  .s7-input-bar {
    display: flex;
    align-items: center;
    gap: 12px;
    background: #F8FAFC;
    border: 2px solid #CBD5E1;
    border-radius: 14px;
    padding: 10px 14px;
  }
  .s7-input-txt { flex: 1; font-size: 20px; font-weight: 800; color: #111827; }
  .s7-send-btn {
    background: #EF4444;
    color: #FFFFFF;
    font-size: 18px;
    font-weight: 900;
    padding: 8px 22px;
    border-radius: 10px;
  }

  /* ROD. Final Brand Card */
  .s7-outro-wrap {
    position: absolute;
    inset: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    gap: 14px;
    padding: 72px 44px 104px;
  }
  .s7-avatar {
    width: 154px;
    height: 154px;
    border-radius: 50%;
    object-fit: cover;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.14);
    border: 4px solid rgba(255, 255, 255, 0.9);
  }
  .s7-name { font-size: 66px; font-weight: 900; color: #141414; line-height: 1.08; margin-top: 4px; }
  .s7-sub { font-size: 30px; font-weight: 600; color: #57534E; }
  .s7-follow-pill {
    margin-top: 6px;
    background: #F2D8AE;
    color: #141414;
    font-size: 35px;
    font-weight: 900;
    padding: 15px 62px;
    border-radius: 999px;
    box-shadow: 0 8px 20px rgba(20, 20, 20, 0.08);
  }
  .s7-freq { font-size: 40px; font-weight: 900; color: #141414; margin-top: 2px; }
  .s7-ep-row { display: flex; gap: 14px; margin-top: 10px; }
  .s7-ep-pill {
    padding: 9px 22px;
    border-radius: 12px;
    border: 2px solid #1E293B;
    background: #FFFFFF;
    font-size: 20px;
    font-weight: 800;
    color: #1E293B;
  }
  .s7-ep-pill.now { background: #141414; color: #FFFFFF; }
  .s7-ep-pill.next { border-style: dashed; background: transparent; color: #57534E; }

  .sim-cursor {
    position: absolute;
    width: 34px;
    height: 34px;
    z-index: 90;
    pointer-events: none;
    filter: drop-shadow(0 4px 8px rgba(0,0,0,0.35));
  }
</style>
</head>
<body>
<div class="stage" id="stage">
  <div class="rod-badge">ROD.每日一期</div>

  <!-- SCENE 1: Hook Before/After -->
  <section class="scene" id="scene-1">
    <div class="s1-title" id="s1-title">把国产电视变成 <span class="em">Apple TV</span></div>
    <div class="s1-tv-card">
      <div class="s1-before-wrap" id="s1-before-wrap">
        <img class="s1-img" src="assets/stock-xiaomi.jpg" alt="电视自带桌面" />
        <div class="s1-warn-chip" id="s1-w1" style="top:22px;left:22px;">开机广告 30s</div>
        <div class="s1-warn-chip" id="s1-w2" style="top:22px;right:22px;">影视 VIP 弹窗</div>
        <div class="s1-warn-chip" id="s1-w3" style="bottom:22px;left:22px;">满屏推荐流</div>
      </div>

      <div class="s1-after-wrap" id="s1-after-wrap" style="clip-path: inset(0 0 0 94%);">
        <img class="s1-img" id="s1-home-img" src="assets/home.jpg" alt="Aerial 干净桌面" />
        <div class="s1-clean-chips" id="s1-clean-chips">
          <span class="s1-clean-chip">✓ 无广告</span>
          <span class="s1-clean-chip">✓ 无推荐流</span>
          <span class="s1-clean-chip">✓ 4K 航拍</span>
        </div>
      </div>

      <div class="s1-divider" id="s1-divider" style="left: 94%;">
        <div class="s1-handle">◀▶</div>
      </div>
      <div class="s1-banner" id="s1-banner">
        <span class="s1-banner-text">ROD.每日一期</span>
        <span class="s1-banner-pill">开源神器</span>
      </div>
    </div>
  </section>

  <!-- SCENE 2: GitHub Dark Repo Card -->
  <section class="scene" id="scene-2">
    <div class="gh-card">
      <div class="gh-topbar">
        <div class="gh-repo-id">
          <span>📦</span>
          <span class="gh-slug">pengchujin / aerial-tv</span>
          <span class="gh-pub">公开开源</span>
        </div>
        <div class="gh-metrics">
          <div class="gh-stat-pill">关注 <span class="gh-stat-num">180+</span></div>
          <div class="gh-stat-pill">复刻 <span class="gh-stat-num">620+</span></div>
          <div class="gh-stat-pill star-hot" id="gh-star-pill">★ 星标 <span class="gh-stat-num" id="gh-star-num">14.5k</span></div>
        </div>
      </div>
      <div class="gh-star-callout" id="gh-star-callout">★ 14,500+ 颗星 · 完全免费</div>
      <div class="gh-body">
        <div class="gh-main">
          <div class="gh-files">
            <div class="gh-file-row"><span class="gh-file-name">📁 app / 桌面核心代码</span><span class="gh-file-msg">极简启动器与毛玻璃底板</span></div>
            <div class="gh-file-row"><span class="gh-file-name">📁 docs / 电视品牌适配指南</span><span class="gh-file-msg">小米 / TCL / 创维 / 索尼</span></div>
            <div class="gh-file-row"><span class="gh-file-name">📄 README.md（简体中文）</span><span class="gh-file-msg">给国产电视的一块干净桌面</span></div>
            <div class="gh-file-row"><span class="gh-file-name">📄 LICENSE（MIT 开源协议）</span><span class="gh-file-msg">免费开源 · 代码透明</span></div>
          </div>
          <div class="gh-readme">
            <div class="gh-readme-head">
              <img src="assets/icon.png" alt="Aerial 图标" />
              <div>
                <div class="gh-readme-title">Aerial</div>
                <div class="gh-readme-sub">给国产电视的一块干净桌面</div>
              </div>
            </div>
            <div class="gh-badges">
              <span class="gh-badge-g">✓ 完全免费开源</span>
              <span class="gh-badge-y">✓ 不用 Root · 不动系统</span>
              <span class="gh-badge-g">✓ 随时一键还原</span>
            </div>
          </div>
        </div>
        <div class="gh-side" id="gh-side">
          <div class="gh-side-h">关于项目</div>
          <div class="gh-side-p">参照 Apple TV 做的国产电视纯净桌面：没有广告，没有推荐流，只有你的软件、壁纸和航拍屏保。</div>
          <div class="gh-rel-box">
            <span style="font-size:17px;font-weight:700;">最新版本</span>
            <span class="gh-rel-tag">v2.28 · 正式版</span>
          </div>
          <div class="gh-side-h" style="margin-top:4px;">支持电视与设备</div>
          <div class="gh-brands" id="gh-brands">
            <span class="gh-brand-chip">小米电视</span>
            <span class="gh-brand-chip">TCL</span>
            <span class="gh-brand-chip">创维</span>
            <span class="gh-brand-chip">索尼</span>
            <span class="gh-brand-chip">投影仪 / 盒子</span>
          </div>
        </div>
      </div>
      <svg class="sim-cursor" id="s2-cursor" viewBox="0 0 24 24">
        <path d="M4 2 L4 20 L9 15 L13 22 L16 20.5 L12 13.5 L19 13.5 Z" fill="#FFFFFF" stroke="#111827" stroke-width="2"/>
      </svg>
    </div>
  </section>

  <!-- SCENE 3: Giant 114 Aerial Callout -->
  <section class="scene" id="scene-3">
    <div class="s3-row">
      <div class="s3-left-card">
        <div class="s3-aer-box">
          <img id="s3-aer-1" src="assets/screensaver-aerial.jpg" alt="4K 航拍屏保 1" />
          <img id="s3-aer-2" src="assets/screensaver-aerial-2.jpg" alt="4K 航拍屏保 2" style="opacity:0;" />
          <div class="s3-aer-hud">
            <div>
              <div style="font-size:19px;font-weight:900;">航拍实景 · 4K 杜比视界</div>
              <div style="font-size:14px;color:#CBD5E1;">待机自动播放，客厅秒变大画框</div>
            </div>
            <div class="s3-aer-prog"><div class="s3-aer-prog-fill" id="s3-aer-prog"></div></div>
          </div>
        </div>
        <div class="s3-feat-list">
          <div class="s3-feat-item">Apple TV 同款片源</div>
          <div class="s3-feat-item">支持 4K 杜比视界</div>
          <div class="s3-feat-item">支持手机传本地视频</div>
        </div>
      </div>
      <div class="s3-right-card" id="s3-right-card">
        <div class="s3-big-num" id="s3-big-num">114</div>
        <div class="s3-big-unit">段 4K 航拍屏保</div>
        <div class="s3-big-desc">把城市夜景、冰川海浪<br/>直接搬进客厅大屏</div>
        <div class="s3-free-pill">全部内置 · 免费看</div>
      </div>
    </div>
  </section>

  <!-- SCENE 4: 100% Native Pixel-Exact Apple TV Desktop + Control Center -->
  <section class="scene" id="scene-4">
    <div class="s4-win">
      <div class="s4-head">
        <div class="s4-brand">
          <img src="assets/icon.png" alt="Aerial" />
          <span>Aerial 电视桌面</span>
          <span class="s4-ver">v2.28 · 全中文</span>
        </div>
        <div class="s4-tabs">
          <div class="s4-tab" id="s4-tab-0">首页毛玻璃底板</div>
          <div class="s4-tab" id="s4-tab-1">极简控制中心</div>
          <div class="s4-tab" id="s4-tab-2">开机自动接管</div>
        </div>
      </div>
      <div class="s4-tv-stage">
        <img class="s4-backdrop" id="s4-backdrop" src="assets/screensaver-aerial.jpg" alt="桌面背景" />
        <div class="s4-clock">
          <div class="s4-clock-date">11月4日 星期三 · 九月廿六</div>
          <div class="s4-clock-time">12:52</div>
          <div class="s4-clock-weather">☁ 17° 安庆 · 阴 · 最高 19° 最低 15°</div>
        </div>
        <div class="s4-status-pill" id="s4-status-pill">✓ 桌面守护已开启 · 开机自动进入</div>

        <!-- Native Frosted-Glass Dock (5 exact HTML cards) -->
        <div class="tv-dock" id="tv-dock">
          <div class="tv-dock-card" id="dock-0" style="background: linear-gradient(135deg, #1E3A8A, #2563EB);">
            <span class="tv-dock-sel">当前选中</span>
            <div class="tv-card-sheen" id="sheen-0"></div>
            <div class="tv-dock-icon">🎮</div>
            <div class="tv-dock-name">HDMI 1 · Switch</div>
          </div>
          <div class="tv-dock-card" id="dock-1" style="background: linear-gradient(135deg, #FB7185, #F43F5E);">
            <span class="tv-dock-sel">当前选中</span>
            <div class="tv-card-sheen" id="sheen-1"></div>
            <div class="tv-dock-icon">📺</div>
            <div class="tv-dock-name">哔哩哔哩</div>
          </div>
          <div class="tv-dock-card" id="dock-2" style="background: linear-gradient(135deg, #4338CA, #6366F1);">
            <span class="tv-dock-sel">当前选中</span>
            <div class="tv-card-sheen" id="sheen-2"></div>
            <div class="tv-dock-icon">☁</div>
            <div class="tv-dock-name">夸克网盘</div>
          </div>
          <div class="tv-dock-card" id="dock-3" style="background: #FFFFFF; color: #DC2626;">
            <span class="tv-dock-sel">当前选中</span>
            <div class="tv-card-sheen" id="sheen-3"></div>
            <div class="tv-dock-name" style="font-size:26px;letter-spacing:1px;">NETFLIX</div>
          </div>
          <div class="tv-dock-card" id="dock-4" style="background: #FFFFFF; color: #111827;">
            <span class="tv-dock-sel">当前选中</span>
            <div class="tv-card-sheen" id="sheen-4"></div>
            <div class="tv-dock-icon">▶</div>
            <div class="tv-dock-name">云视听极光</div>
          </div>
        </div>

        <!-- Native Sliding Apple TV Control Center -->
        <div class="tv-cc" id="tv-cc">
          <div class="cc-top">
            <span class="cc-time">12:52</span>
            <span class="cc-date">11月4日 星期三</span>
          </div>
          <div class="cc-btns">
            <div class="cc-btn"><div class="cc-circle lit" id="cc-src-btn">⇄</div><span>信号源</span></div>
            <div class="cc-btn"><div class="cc-circle">📶</div><span>网络</span></div>
            <div class="cc-btn"><div class="cc-circle">⚙</div><span>设置</span></div>
          </div>
          <div class="cc-slider-row">
            <span>🔊</span>
            <div class="cc-track"><div class="cc-fill" id="cc-vol-fill" style="width:28%;"></div></div>
            <span class="cc-val" id="cc-vol-val">28</span>
          </div>
          <div class="cc-slider-row">
            <span>☀</span>
            <div class="cc-track"><div class="cc-fill" id="cc-bri-fill" style="width:40%;"></div></div>
            <span class="cc-val" id="cc-bri-val">40</span>
          </div>
          <div class="cc-foot">
            <span>● 桌面守护已开启</span>
            <span style="color:#CBD5E1;">Aerial v2.28</span>
          </div>
        </div>

        <svg class="sim-cursor" id="s4-cursor" viewBox="0 0 24 24">
          <path d="M4 2 L4 20 L9 15 L13 22 L16 20.5 L12 13.5 L19 13.5 Z" fill="#FFFFFF" stroke="#111827" stroke-width="2"/>
        </svg>
      </div>
      <div class="s4-kpi-row">
        <div class="s4-kpi">
          <div class="s4-kpi-label">适配电视品牌</div>
          <div class="s4-kpi-val" style="font-size:19px;">小米·TCL·创维·索尼</div>
          <div class="s4-kpi-sub">盒子与投影仪通用</div>
        </div>
        <div class="s4-kpi">
          <div class="s4-kpi-label">内置航拍屏保</div>
          <div class="s4-kpi-val">114 段 4K</div>
          <div class="s4-kpi-sub">支持杜比视界</div>
        </div>
        <div class="s4-kpi">
          <div class="s4-kpi-label">系统安全性</div>
          <div class="s4-kpi-val">免 Root</div>
          <div class="s4-kpi-sub">不动原系统应用</div>
        </div>
        <div class="s4-kpi green" id="s4-kpi-3">
          <div class="s4-kpi-label">开源费用</div>
          <div class="s4-kpi-val">¥0.00</div>
          <div class="s4-kpi-sub">零广告 · 零会员</div>
        </div>
      </div>
    </div>
  </section>

  <!-- SCENE 5: Live Synced Phone Drag-and-Drop to TV Grid -->
  <section class="scene" id="scene-5">
    <div class="s5-layout">
      <div class="s5-tv-win">
        <div class="win-bar">
          <span>📺 电视主屏幕实时画面</span>
          <span class="sync-toast" id="s5-toast">✓ 扫码直连 · 准备同步</span>
        </div>
        <div class="s5-tv-stage">
          <img class="s5-tv-bg" src="assets/home.jpg" alt="电视背景" />
          <div class="s5-tv-tile" id="tv-tile-0" style="background:linear-gradient(135deg,#FB7185,#F43F5E);">
            <div style="font-size:34px;">📺</div>
            <div style="font-size:21px;font-weight:900;">哔哩哔哩</div>
          </div>
          <div class="s5-tv-tile" id="tv-tile-1" style="background:linear-gradient(135deg,#EF4444,#DC2626);">
            <div style="font-size:34px;">🎮</div>
            <div style="font-size:21px;font-weight:900;">Switch 游戏机</div>
          </div>
          <div class="s5-tv-tile" id="tv-tile-2" style="background:linear-gradient(135deg,#4338CA,#6366F1);">
            <div style="font-size:34px;">☁</div>
            <div style="font-size:21px;font-weight:900;">夸克网盘</div>
          </div>
          <div class="s5-tv-tile" id="tv-tile-3" style="background:linear-gradient(135deg,#1D4ED8,#2563EB);">
            <div style="font-size:34px;">🕹</div>
            <div style="font-size:21px;font-weight:900;">PS5 主机</div>
          </div>
          <div class="s5-tv-tile" id="tv-tile-4" style="background:linear-gradient(135deg,#059669,#10B981);">
            <div style="font-size:34px;">▶</div>
            <div style="font-size:21px;font-weight:900;">云视听极光</div>
          </div>
          <div class="s5-tv-tile" id="tv-tile-5" style="background:linear-gradient(135deg,#0EA5E9,#0284C7);">
            <div style="font-size:34px;">🎬</div>
            <div style="font-size:21px;font-weight:900;">银河奇异果</div>
          </div>
          <div class="s5-tv-badge-pop">
            <span id="s5-pop-text">扫码打开手机网页，直接拖动调整图标</span>
            <span style="color:#FACC15;">局域网秒同步</span>
          </div>
        </div>
      </div>

      <div class="s5-phone-win">
        <div class="win-bar">
          <span>📱 手机扫码整理</span>
          <span style="font-size:14px;color:#0E9F6E;background:#ECFDF5;padding:4px 10px;border-radius:999px;">已连接电视</span>
        </div>
        <div class="s5-phone-canvas">
          <div class="s5-p-tile" id="p-tile-0">
            <span class="s5-p-icon" style="background:#FB7185;">B站</span>
            <div>
              <div class="s5-p-name">哔哩哔哩</div>
              <div class="s5-p-tag" id="p-tag-0">第 1 位 · 玻璃底板</div>
            </div>
          </div>
          <div class="s5-p-tile" id="p-tile-1">
            <span class="s5-p-icon" style="background:#EF4444;">NS</span>
            <div>
              <div class="s5-p-name">Switch 游戏机</div>
              <div class="s5-p-tag" id="p-tag-1">HDMI 1 · 快捷入口</div>
            </div>
          </div>
          <div class="s5-p-tile" id="p-tile-2" style="left:12px;top:228px;">
            <span class="s5-p-icon" style="background:#2563EB;">PS5</span>
            <div>
              <div class="s5-p-name">PS5 主机</div>
              <div class="s5-p-tag">HDMI 2 · 专属图标</div>
            </div>
          </div>
          <div class="s5-p-tile" id="p-tile-3" style="left:198px;top:228px;">
            <span class="s5-p-icon" style="background:#10B981;">奇异果</span>
            <div>
              <div class="s5-p-name">银河奇异果</div>
              <div class="s5-p-tag">长按拖动排序</div>
            </div>
          </div>
        </div>
        <div class="s5-toggle-row">
          <span>开机自动进入 Aerial 桌面</span>
          <div class="s5-switch" id="s5-switch">
            <div class="s5-switch-knob" id="s5-switch-knob"></div>
          </div>
        </div>
        <div class="s5-dark-footer">手机改完，<span>电视画面实时跟着变</span></div>
        <svg class="sim-cursor" id="s5-cursor" viewBox="0 0 24 24">
          <path d="M4 2 L4 20 L9 15 L13 22 L16 20.5 L12 13.5 L19 13.5 Z" fill="#FFFFFF" stroke="#111827" stroke-width="2"/>
        </svg>
      </div>
    </div>
  </section>

  <!-- SCENE 6: Easy Install (USB + Yellow Typewriter AI Bar) -->
  <section class="scene" id="scene-6">
    <div class="s6-win">
      <div class="s6-side">
        <div class="s6-side-title"><span>🔌</span> <span>方式一：U 盘直装</span></div>
        <div class="s6-usb-card" id="s6-usb-card">
          <span class="s6-pill-y">不用电脑 · 有手就行</span>
          <div class="s6-usb-step"><span class="s6-usb-num" id="s6-u1">1</span><span>下载安装包拷贝进 U 盘</span></div>
          <div class="s6-usb-step"><span class="s6-usb-num" id="s6-u2">2</span><span>把 U 盘直接插到电视上</span></div>
          <div class="s6-usb-step"><span class="s6-usb-num" id="s6-u3">3</span><span>文件管理器点开即可安装</span></div>
        </div>
        <div class="s6-restore-box" id="s6-restore-box">
          🛡 零风险放心试：不满意随时可卸载或还原回电视原桌面
        </div>
      </div>
      <div class="s6-main">
        <div class="s6-main-head">
          <span>方式二：AI 助手一句话帮装</span>
          <span class="s6-tag-g">全程免 Root · 自动搞定</span>
        </div>
        <div class="s6-yellow-prompt" id="s6-yp-box">
          <span class="s6-yp-tag">发给 AI</span>
          <span class="s6-yp-text" id="s6-yp-text">帮我给客厅电视装上 Aerial 干净桌面</span>
          <span class="s6-yp-send" id="s6-yp-send">发送 ↗</span>
        </div>
        <div class="s6-step-list">
          <div class="s6-step-row"><div class="s6-step-bar" id="s6-bar-0"></div><div class="s6-step-left"><span class="s6-chk" id="s6-chk-0">✓</span><span>无线连接电视（不用拆机、不用 Root）</span></div><span class="s6-time">2s</span></div>
          <div class="s6-step-row"><div class="s6-step-bar" id="s6-bar-1"></div><div class="s6-step-left"><span class="s6-chk" id="s6-chk-1">✓</span><span>下载并安装 Aerial v2.28 安装包</span></div><span class="s6-time">14s</span></div>
          <div class="s6-step-row"><div class="s6-step-bar" id="s6-bar-2"></div><div class="s6-step-left"><span class="s6-chk" id="s6-chk-2">✓</span><span>开启桌面守护与开机自动接管</span></div><span class="s6-time">3s</span></div>
          <div class="s6-step-row"><div class="s6-step-bar" id="s6-bar-3"></div><div class="s6-step-left"><span class="s6-chk" id="s6-chk-3">✓</span><span>启动纯净桌面，优化完成</span></div><span class="s6-time">1s</span></div>
        </div>
        <div class="s6-done-banner" id="s6-done-banner">
          <span>✓</span>
          <span>Aerial v2.28 装好了！不满意随时一键还原原桌面</span>
        </div>
      </div>
      <svg class="sim-cursor" id="s6-cursor" viewBox="0 0 24 24">
        <path d="M4 2 L4 20 L9 15 L13 22 L16 20.5 L12 13.5 L19 13.5 Z" fill="#FFFFFF" stroke="#111827" stroke-width="2"/>
      </svg>
    </div>
  </section>

  <!-- SCENE 7: Interactive DM Card -> ROD. Ending Card -->
  <section class="scene" id="scene-7">
    <!-- B1: Interactive DM Split Card -->
    <div class="s7-dm-wrap" id="s7-dm-wrap">
      <div class="s7-dm-row">
        <div class="s7-cover-card">
          <span class="s7-mini-badge">ROD.每日一期</span>
          <div class="s7-cover-h">把国产电视变成 <span>Apple TV</span></div>
          <div class="s7-cover-img"><img src="assets/home.jpg" alt="Aerial 桌面" /></div>
          <div class="s7-cover-foot">私信发送「电视」，安装包 + 教程发你</div>
        </div>
        <div class="s7-chat-card">
          <div class="s7-chat-head">
            <span>💬 私信 · ROD.</span>
            <span style="font-size:15px;color:#0E9F6E;background:#ECFDF5;padding:4px 12px;border-radius:999px;">自动秒回</span>
          </div>
          <div class="s7-chat-body">
            <div class="s7-msg-user" id="s7-msg-user">电视</div>
            <div class="s7-msg-rod" id="s7-msg-rod">
              <img src="assets/rod_avatar.png" alt="ROD." />
              <div class="s7-rod-bubble">
                <div class="s7-rod-text">已发你！Aerial 最新安装包 + 保姆级教程</div>
                <div class="s7-attach">📦 Aerial_v2.28_安装包 + 安装教程.zip</div>
              </div>
            </div>
          </div>
          <div class="s7-input-bar">
            <span class="s7-input-txt" id="s7-input-txt">电视</span>
            <span class="s7-send-btn" id="s7-send-btn">发送</span>
          </div>
          <svg class="sim-cursor" id="s7-dm-cursor" viewBox="0 0 24 24">
            <path d="M4 2 L4 20 L9 15 L13 22 L16 20.5 L12 13.5 L19 13.5 Z" fill="#FFFFFF" stroke="#111827" stroke-width="2"/>
          </svg>
        </div>
      </div>
    </div>

    <!-- B2: ROD. Brand Ending Card -->
    <div class="s7-outro-wrap" id="s7-outro-wrap" style="opacity:0;">
      <img class="s7-avatar" src="assets/rod_avatar.png" alt="ROD. 头像" />
      <div class="s7-name">ROD.</div>
      <div class="s7-sub">每天分享实用工具</div>
      <div class="s7-follow-pill" id="s7-follow-pill">+ 关注</div>
      <div class="s7-freq">每天一期</div>
      <div class="s7-ep-row">
        <span class="s7-ep-pill">往期工具</span>
        <span class="s7-ep-pill">昨日分享</span>
        <span class="s7-ep-pill now">今日 · Aerial</span>
        <span class="s7-ep-pill next">明天 · 待更新</span>
      </div>
      <svg class="sim-cursor" id="s7-outro-cursor" viewBox="0 0 24 24">
        <path d="M4 2 L4 20 L9 15 L13 22 L16 20.5 L12 13.5 L19 13.5 Z" fill="#FFFFFF" stroke="#111827" stroke-width="2"/>
      </svg>
    </div>
  </section>

  <!-- Burned-in Subtitle -->
  <div class="subtitle-wrap" id="sub-wrap">
    <div class="subtitle-pill" id="sub-pill"></div>
  </div>
</div>

<script>
window.__TIMELINE__ = __TIMELINE_JSON__;

(function() {
  const TL = window.__TIMELINE__;
  const scenes = TL.scenes;
  const beats = TL.beats;
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, p) => a + (b - a) * clamp(p, 0, 1);
  const easeOut = p => { const x = clamp(p, 0, 1); return 1 - Math.pow(1 - x, 3); };
  const easeInOut = p => { const x = clamp(p, 0, 1); return x < 0.5 ? 4*x*x*x : 1 - Math.pow(-2*x + 2, 3)/2; };
  const spring = p => {
    const x = clamp(p, 0, 1);
    if (x === 0 || x === 1) return x;
    return 1 - Math.pow(2, -10 * x) * Math.cos((x * 10 - 0.75) * (2 * Math.PI / 3));
  };

  const sceneEls = {};
  for (let i = 1; i <= 7; i++) sceneEls[i] = document.getElementById("scene-" + i);
  const subWrap = document.getElementById("sub-wrap");
  const subPill = document.getElementById("sub-pill");

  function findActiveScene(t) {
    for (let i = 0; i < scenes.length; i++) {
      if (t >= scenes[i].start_sec && (t < scenes[i].end_sec || i === scenes.length - 1)) return scenes[i];
    }
    return scenes[0];
  }
  function findActiveBeat(t) {
    for (let i = 0; i < beats.length; i++) {
      if (t >= beats[i].start_sec && (t < beats[i].end_sec || i === beats.length - 1)) return beats[i];
    }
    return beats[0];
  }

  function updateScene1(sc, t) {
    const b1 = sc.beats[0], b2 = sc.beats[1], b3 = sc.beats[2];
    const title = document.getElementById("s1-title");
    const banner = document.getElementById("s1-banner");
    const afterWrap = document.getElementById("s1-after-wrap");
    const divider = document.getElementById("s1-divider");
    const homeImg = document.getElementById("s1-home-img");

    const titleP = spring((t - sc.start_sec) / 0.45);
    title.style.transform = `scale(${lerp(0.92, 1.0, titleP).toFixed(4)})`;

    const bannerFade = 1 - easeOut((t - (b1.end_sec - 0.12)) / 0.25);
    banner.style.opacity = bannerFade.toFixed(3);
    banner.style.transform = `translateY(calc(-50% + ${lerp(0, -18, 1 - bannerFade).toFixed(1)}px))`;

    // Pulse warning chips during B1
    const pulse = 1 + 0.04 * Math.sin(t * 7.5);
    ["s1-w1", "s1-w2", "s1-w3"].forEach((id, i) => {
      const el = document.getElementById(id);
      el.style.transform = `scale(${(i === 0 ? pulse : 1).toFixed(4)})`;
    });

    const wipeProg = easeInOut((t - b2.start_sec) / ((b3.start_sec + 0.65) - b2.start_sec));
    const pct = lerp(94, 0, wipeProg);
    document.getElementById("s1-before-wrap").style.clipPath = `inset(0 ${(100 - pct).toFixed(2)}% 0 0)`;
    afterWrap.style.clipPath = `inset(0 0 0 ${pct.toFixed(2)}%)`;
    divider.style.left = `${pct.toFixed(2)}%`;
    divider.style.opacity = pct < 1.5 ? "0" : "1";

    const cleanP = easeOut((t - (b2.start_sec + 0.3)) / 0.45);
    document.getElementById("s1-clean-chips").style.opacity = cleanP.toFixed(3);
    homeImg.style.transform = `scale(${lerp(1.0, 1.04, clamp((t - b2.start_sec) / 4.0, 0, 1)).toFixed(4)})`;
  }

  function updateScene2(sc, t) {
    const b1 = sc.beats[0], b2 = sc.beats[1];
    const starPill = document.getElementById("gh-star-pill");
    const starNum = document.getElementById("gh-star-num");
    const starCallout = document.getElementById("gh-star-callout");
    const side = document.getElementById("gh-side");
    const chips = document.querySelectorAll("#gh-brands .gh-brand-chip");
    const cursor = document.getElementById("s2-cursor");

    const p1 = clamp((t - b1.start_sec) / Math.max(0.5, b1.end_sec - b1.start_sec), 0, 1);
    const val = lerp(1.2, 14.5, easeOut(p1 / 0.55));
    starNum.textContent = `${val.toFixed(1)}k`;

    const inB2 = t >= b2.start_sec;
    starPill.classList.toggle("star-hot", !inB2);
    side.classList.toggle("hot", inB2);

    const callP = inB2 ? Math.max(0, 1 - easeOut((t - b2.start_sec) / 0.2)) : spring((t - (b1.start_sec + 0.35)) / 0.4);
    starCallout.style.opacity = callP.toFixed(3);
    starCallout.style.transform = `scale(${lerp(0.85, 1.0, callP).toFixed(4)})`;

    const p2 = clamp((t - b2.start_sec) / Math.max(0.5, b2.end_sec - b2.start_sec), 0, 1);
    chips.forEach((ch, idx) => {
      const lit = inB2 && p2 >= idx * 0.14;
      ch.classList.toggle("lit", lit);
      if (lit) {
        const sp = spring((p2 - idx * 0.14) / 0.22);
        ch.style.transform = `scale(${lerp(0.92, 1.0, sp).toFixed(4)})`;
      } else {
        ch.style.transform = "scale(1)";
      }
    });

    const moveP = easeInOut((t - (b2.start_sec - 0.15)) / 0.7);
    cursor.style.left = `${lerp(1030, 860 + p2 * 120, moveP).toFixed(1)}px`;
    cursor.style.top = `${lerp(28, 455, moveP).toFixed(1)}px`;
  }

  function updateScene3(sc, t) {
    const b1 = sc.beats[0];
    const p = clamp((t - b1.start_sec) / Math.max(0.5, b1.end_sec - b1.start_sec), 0, 1);
    const aer1 = document.getElementById("s3-aer-1");
    const aer2 = document.getElementById("s3-aer-2");
    aer1.style.transform = `scale(${lerp(1.18, 1.24, p).toFixed(4)})`;
    aer2.style.opacity = easeInOut((p - 0.42) / 0.25).toFixed(3);
    aer2.style.transform = `scale(${lerp(1.12, 1.06, p).toFixed(4)})`;
    document.getElementById("s3-aer-prog").style.width = `${lerp(15, 92, p).toFixed(1)}%`;

    const numVal = Math.round(lerp(1, 114, easeOut(p / 0.55)));
    document.getElementById("s3-big-num").textContent = String(numVal);
    const cardP = spring(p / 0.45);
    document.getElementById("s3-right-card").style.transform = `scale(${lerp(0.95, 1.0, cardP).toFixed(4)})`;
  }

  function updateScene4(sc, t) {
    const b1 = sc.beats[0], b2 = sc.beats[1], b3 = sc.beats[2];
    const tabs = [0, 1, 2].map(i => document.getElementById("s4-tab-" + i));
    const cards = [0, 1, 2, 3, 4].map(i => document.getElementById("dock-" + i));
    const cc = document.getElementById("tv-cc");
    const ccSrc = document.getElementById("cc-src-btn");
    const volFill = document.getElementById("cc-vol-fill");
    const volVal = document.getElementById("cc-vol-val");
    const briFill = document.getElementById("cc-bri-fill");
    const briVal = document.getElementById("cc-bri-val");
    const statusPill = document.getElementById("s4-status-pill");
    const cursor = document.getElementById("s4-cursor");
    const backdrop = document.getElementById("s4-backdrop");

    // Ambient gentle parallax pan across entire Scene 4
    const scP = clamp((t - sc.start_sec) / Math.max(1.0, sc.end_sec - sc.start_sec), 0, 1);
    backdrop.style.transform = `scale(1.05) translateX(${lerp(0, -18, scP).toFixed(1)}px)`;

    let tabIdx = 0;
    if (t >= b3.start_sec) tabIdx = 2;
    else if (t >= b2.start_sec) tabIdx = 1;
    tabs.forEach((tb, i) => tb.classList.toggle("active", i === tabIdx));

    // Dock Focus Sweep during B1 (exact DOM card wrap — 0px error!)
    let focusIdx = -1;
    if (t < b2.start_sec) {
      const p1 = clamp((t - b1.start_sec) / Math.max(0.5, b1.end_sec - b1.start_sec), 0, 1);
      focusIdx = Math.min(3, Math.floor(p1 * 3.8));
      const localP = (p1 * 3.8) - focusIdx;
      cards.forEach((c, i) => {
        const isF = i === focusIdx;
        c.classList.toggle("focused", isF);
        const s = isF ? lerp(1.03, 1.13, spring(localP / 0.5)) : 1.0;
        const y = isF ? lerp(0, -8, spring(localP / 0.5)) : 0;
        c.style.transform = `scale(${s.toFixed(4)}) translateY(${y.toFixed(1)}px)`;
        const sheen = document.getElementById("sheen-" + i);
        if (isF) {
          sheen.style.opacity = "1";
          sheen.style.transform = `translateX(${lerp(-120, 120, easeInOut(localP)).toFixed(1)}%)`;
        } else {
          sheen.style.opacity = "0";
        }
      });
    } else {
      cards.forEach(c => {
        c.classList.remove("focused");
        c.style.transform = "scale(1)";
      });
    }

    // Control Center Slide-In during B2
    if (t >= b2.start_sec && t < b3.start_sec) {
      const p2 = clamp((t - b2.start_sec) / Math.max(0.5, b2.end_sec - b2.start_sec), 0, 1);
      const slide = easeOut(p2 / 0.28);
      cc.style.opacity = slide.toFixed(3);
      cc.style.transform = `translateX(${lerp(115, 0, slide).toFixed(1)}%)`;
      ccSrc.classList.toggle("lit", p2 > 0.25);

      const slP = easeInOut((p2 - 0.35) / 0.55);
      const vol = Math.round(lerp(28, 68, slP));
      const bri = Math.round(lerp(40, 84, slP));
      volFill.style.width = `${vol}%`;
      volVal.textContent = String(vol);
      briFill.style.width = `${bri}%`;
      briVal.textContent = String(bri);

      cursor.style.opacity = "1";
      if (p2 < 0.35) {
        cursor.style.left = `${lerp(920, 818, easeInOut(p2 / 0.35)).toFixed(1)}px`;
        cursor.style.top = `${lerp(260, 118, easeInOut(p2 / 0.35)).toFixed(1)}px`;
      } else {
        cursor.style.left = `${lerp(850, 975, slP).toFixed(1)}px`;
        cursor.style.top = "218px";
      }
      statusPill.style.opacity = "0";
    } else if (t >= b3.start_sec) {
      const p3 = clamp((t - b3.start_sec) / Math.max(0.4, b3.end_sec - b3.start_sec), 0, 1);
      const slideOut = easeOut(p3 / 0.25);
      cc.style.opacity = (1 - slideOut).toFixed(3);
      cc.style.transform = `translateX(${lerp(0, 115, slideOut).toFixed(1)}%)`;
      cursor.style.opacity = "0";

      const stP = spring((p3 - 0.15) / 0.4);
      statusPill.style.opacity = stP.toFixed(3);
      statusPill.style.transform = `scale(${lerp(0.88, 1.0, stP).toFixed(4)})`;

      const kpi3 = document.getElementById("s4-kpi-3");
      kpi3.style.transform = `scale(${(1 + 0.04 * Math.sin(p3 * Math.PI * 2)).toFixed(4)})`;
    } else {
      cc.style.opacity = "0";
      cc.style.transform = "translateX(115%)";
      statusPill.style.opacity = "0";
      cursor.style.opacity = "0";
      document.getElementById("s4-kpi-3").style.transform = "scale(1)";
    }
  }

  function updateScene5(sc, t) {
    const b1 = sc.beats[0], b2 = sc.beats[1];
    const pTile0 = document.getElementById("p-tile-0");
    const pTile1 = document.getElementById("p-tile-1");
    const tvTiles = [0, 1, 2, 3, 4, 5].map(i => document.getElementById("tv-tile-" + i));
    const sw = document.getElementById("s5-switch");
    const knob = document.getElementById("s5-switch-knob");
    const toast = document.getElementById("s5-toast");
    const popText = document.getElementById("s5-pop-text");
    const cursor = document.getElementById("s5-cursor");

    // TV 3x2 grid base coordinates inside s5-tv-stage (approx 670x580)
    const tvCoords = [
      [22, 24], [244, 24], [466, 24],
      [22, 206], [244, 206], [466, 206]
    ];
    // Phone top row coordinates inside s5-phone-canvas (approx 384x444)
    const pSlot0 = [12, 12];
    const pSlot1 = [198, 12];

    if (t < b2.start_sec) {
      // Initial state
      pTile0.style.left = pSlot0[0] + "px"; pTile0.style.top = pSlot0[1] + "px";
      pTile1.style.left = pSlot1[0] + "px"; pTile1.style.top = pSlot1[1] + "px";
      pTile0.classList.remove("active", "dragging");
      pTile1.classList.remove("active", "dragging");
      pTile1.style.transform = "scale(1)";
      tvTiles.forEach((el, i) => {
        el.style.left = tvCoords[i][0] + "px";
        el.style.top = tvCoords[i][1] + "px";
        el.classList.remove("swapped");
      });
      sw.classList.remove("on");
      knob.style.left = "3px";
      toast.textContent = "✓ 扫码直连 · 准备同步";
      popText.textContent = "扫码打开手机网页，直接拖动调整图标";
      cursor.style.left = "285px"; cursor.style.top = "170px";
    } else {
      const p2 = clamp((t - b2.start_sec) / Math.max(0.6, b2.end_sec - b2.start_sec), 0, 1);
      // Drag Switch (tile 1) from pSlot1 -> pSlot0 between p2=[0.12..0.52]
      const dragP = easeInOut((p2 - 0.12) / 0.40);
      const isDragging = p2 >= 0.12 && p2 <= 0.56;
      const dropped = p2 > 0.52;

      const x1 = lerp(pSlot1[0], pSlot0[0], dragP);
      const y1 = pSlot1[1] - (isDragging ? 12 * Math.sin(dragP * Math.PI) : 0);
      const x0 = lerp(pSlot0[0], pSlot1[0], easeInOut((p2 - 0.26) / 0.26));

      pTile1.style.left = x1.toFixed(1) + "px";
      pTile1.style.top = y1.toFixed(1) + "px";
      pTile1.classList.toggle("dragging", isDragging);
      pTile1.classList.toggle("active", dropped);
      pTile1.style.transform = `scale(${isDragging ? 1.07 : 1.0})`;

      pTile0.style.left = x0.toFixed(1) + "px";
      pTile0.style.top = pSlot0[1] + "px";

      // TV tiles 0 & 1 physically swap smoothly right after phone drops!
      const tvSwapP = spring((p2 - 0.52) / 0.25);
      tvTiles.forEach((el, i) => {
        if (i === 0) {
          el.style.left = lerp(tvCoords[0][0], tvCoords[1][0], tvSwapP).toFixed(1) + "px";
          el.style.top = tvCoords[0][1] + "px";
        } else if (i === 1) {
          el.style.left = lerp(tvCoords[1][0], tvCoords[0][0], tvSwapP).toFixed(1) + "px";
          el.style.top = tvCoords[1][1] + "px";
          el.classList.toggle("swapped", dropped);
        } else {
          el.style.left = tvCoords[i][0] + "px";
          el.style.top = tvCoords[i][1] + "px";
        }
      });

      // Toggle switch flips ON during p2=[0.66..0.90]
      const swP = easeOut((p2 - 0.66) / 0.22);
      sw.classList.toggle("on", swP > 0.5);
      knob.style.left = `${lerp(3, 27, swP).toFixed(1)}px`;

      toast.textContent = dropped ? "✓ 电视主屏已实时同步" : "⟳ 正在拖动 Switch 图标…";
      popText.textContent = dropped ? "✓ 已同步：Switch 置顶为第 1 位快捷入口" : "手机拖动排序中…";

      if (p2 <= 0.56) {
        cursor.style.left = `${(x1 + 92).toFixed(1)}px`;
        cursor.style.top = `${(y1 + 145).toFixed(1)}px`;
      } else {
        const cP = easeInOut((p2 - 0.56) / 0.22);
        cursor.style.left = `${lerp(104, 362, cP).toFixed(1)}px`;
        cursor.style.top = `${lerp(155, 576, cP).toFixed(1)}px`;
      }
    }
  }

  function updateScene6(sc, t) {
    const b1 = sc.beats[0], b2 = sc.beats[1], b3 = sc.beats[2];
    const usbCard = document.getElementById("s6-usb-card");
    const uNums = ["s6-u1", "s6-u2", "s6-u3"].map(id => document.getElementById(id));
    const ypText = document.getElementById("s6-yp-text");
    const ypSend = document.getElementById("s6-yp-send");
    const cursor = document.getElementById("s6-cursor");
    const doneBanner = document.getElementById("s6-done-banner");
    const restoreBox = document.getElementById("s6-restore-box");

    const inB1 = t < b2.start_sec;
    usbCard.classList.toggle("hot", inB1);
    const p1 = clamp((t - b1.start_sec) / Math.max(0.4, b1.end_sec - b1.start_sec), 0, 1);
    uNums.forEach((n, i) => n.classList.toggle("done", !inB1 || p1 >= i * 0.28));

    const fullPrompt = "帮我给客厅电视装上 Aerial 干净桌面";
    if (inB1) {
      ypText.textContent = "";
      cursor.style.opacity = "0";
    } else {
      const p2 = clamp((t - b2.start_sec) / Math.max(0.5, b2.end_sec - b2.start_sec), 0, 1);
      const charN = Math.round(lerp(4, fullPrompt.length, easeOut(p2 / 0.35)));
      ypText.textContent = fullPrompt.slice(0, charN);
      cursor.style.opacity = t < b3.start_sec ? "1" : "0";
      const clickP = easeInOut((p2 - 0.25) / 0.20);
      cursor.style.left = `${lerp(880, 1055, clickP).toFixed(1)}px`;
      cursor.style.top = `${lerp(200, 118, clickP).toFixed(1)}px`;
      ypSend.style.transform = `scale(${(p2 > 0.42 && p2 < 0.55) ? 0.92 : 1.0})`;
    }

    // 4 step progress bars animate sequentially after prompt send
    for (let i = 0; i < 4; i++) {
      const bar = document.getElementById("s6-bar-" + i);
      const chk = document.getElementById("s6-chk-" + i);
      const startAt = b2.start_sec + 0.55 + i * 0.42;
      const fillP = t >= b3.start_sec ? 1.0 : clamp((t - startAt) / 0.42, 0, 1);
      bar.style.width = `${(fillP * 100).toFixed(1)}%`;
      chk.classList.toggle("ok", fillP >= 0.85);
    }

    const bP = t >= b3.start_sec ? spring((t - b3.start_sec) / 0.42) : 0;
    doneBanner.style.opacity = bP.toFixed(3);
    doneBanner.style.transform = `scale(${lerp(0.95, 1.0, bP).toFixed(4)})`;
    restoreBox.style.boxShadow = t >= b3.start_sec ? "0 0 0 4px rgba(245, 158, 11, 0.38)" : "none";
  }

  function updateScene7(sc, t) {
    const b1 = sc.beats[0], b2 = sc.beats[1];
    const dmWrap = document.getElementById("s7-dm-wrap");
    const outroWrap = document.getElementById("s7-outro-wrap");
    const inputTxt = document.getElementById("s7-input-txt");
    const sendBtn = document.getElementById("s7-send-btn");
    const msgUser = document.getElementById("s7-msg-user");
    const msgRod = document.getElementById("s7-msg-rod");
    const dmCursor = document.getElementById("s7-dm-cursor");
    const followPill = document.getElementById("s7-follow-pill");
    const outroCursor = document.getElementById("s7-outro-cursor");

    if (t < b2.start_sec) {
      dmWrap.style.opacity = "1";
      outroWrap.style.opacity = "0";
      const p1 = clamp((t - b1.start_sec) / Math.max(0.5, b1.end_sec - b1.start_sec), 0, 1);

      // Type "电视" (0..0.22), click Send (0.22..0.38), user bubble (0.38+), ROD reply (0.55+)
      const typed = p1 < 0.12 ? "电" : (p1 < 0.38 ? "电视" : "");
      inputTxt.textContent = typed || "已发送…";
      inputTxt.style.color = typed ? "#111827" : "#94A3B8";
      sendBtn.style.transform = `scale(${(p1 > 0.28 && p1 < 0.40) ? 0.90 : 1.0})`;

      const uP = spring((p1 - 0.35) / 0.22);
      msgUser.style.opacity = uP.toFixed(3);
      msgUser.style.transform = `translateY(${lerp(12, 0, uP).toFixed(1)}px)`;

      const rP = spring((p1 - 0.54) / 0.26);
      msgRod.style.opacity = rP.toFixed(3);
      msgRod.style.transform = `translateY(${lerp(14, 0, rP).toFixed(1)}px)`;

      const cMove = easeInOut(p1 / 0.32);
      dmCursor.style.left = `${lerp(220, 515, cMove).toFixed(1)}px`;
      dmCursor.style.top = `${lerp(480, 610, cMove).toFixed(1)}px`;
    } else {
      const p2 = clamp((t - b2.start_sec) / Math.max(0.5, b2.end_sec - b2.start_sec), 0, 1);
      const trans = easeOut(p2 / 0.22);
      dmWrap.style.opacity = (1 - trans).toFixed(3);
      outroWrap.style.opacity = trans.toFixed(3);

      const clicked = p2 >= 0.40;
      followPill.textContent = clicked ? "✓ 已关注" : "+ 关注";
      const pop = clicked ? spring((p2 - 0.40) / 0.28) : 1.0;
      followPill.style.transform = `scale(${(clicked ? lerp(0.92, 1.0, pop) : 1.0).toFixed(4)})`;

      const oc = easeInOut((p2 - 0.12) / 0.28);
      outroCursor.style.left = `${lerp(900, 755, oc).toFixed(1)}px`;
      outroCursor.style.top = `${lerp(690, 582, oc).toFixed(1)}px`;
    }
  }

  window.__setVideoTime = function(t) {
    const sc = findActiveScene(t);
    const bt = findActiveBeat(t);

    for (let i = 1; i <= 7; i++) {
      const el = sceneEls[i];
      if (i === sc.scene) {
        const enterP = spring((t - sc.start_sec) / 0.28);
        el.style.opacity = clamp((t - sc.start_sec) / 0.16, 0, 1).toFixed(3);
        el.style.transform = `translateY(${lerp(14, 0, enterP).toFixed(1)}px)`;
      } else {
        el.style.opacity = "0";
      }
    }

    if (sc.scene === 1) updateScene1(sc, t);
    else if (sc.scene === 2) updateScene2(sc, t);
    else if (sc.scene === 3) updateScene3(sc, t);
    else if (sc.scene === 4) updateScene4(sc, t);
    else if (sc.scene === 5) updateScene5(sc, t);
    else if (sc.scene === 6) updateScene6(sc, t);
    else if (sc.scene === 7) updateScene7(sc, t);

    if (bt && bt.sub_html) {
      subWrap.style.opacity = "1";
      subPill.innerHTML = bt.sub_html;
    } else {
      subWrap.style.opacity = "0";
    }
  };

  window.__setVideoTime(0);
  const imgs = Array.from(document.querySelectorAll("img"));
  Promise.all(imgs.map(im => im.complete ? Promise.resolve() : new Promise(res => {
    im.addEventListener("load", res, { once: true });
    im.addEventListener("error", res, { once: true });
  }))).then(() => {
    window.__setVideoTime(0);
    window.__videoReady = true;
  });
})();
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True, help="Project folder containing project_spec.json & timeline.json")
    args = parser.parse_args()

    proj_dir = Path(args.project).resolve()
    spec = json.loads((proj_dir / "project_spec.json").read_text(encoding="utf-8"))
    tl = json.loads((proj_dir / "timeline.json").read_text(encoding="utf-8"))

    for sc in tl["scenes"]:
        for bt in sc["beats"]:
            bt["sub_html"] = render_highlighted_sub(bt["sub_text"], bt.get("highlights", []))
    for bt in tl["beats"]:
        bt["sub_html"] = render_highlighted_sub(bt["sub_text"], bt.get("highlights", []))

    out_html = (
        HTML_TEMPLATE
        .replace("__TITLE__", html.escape(spec["meta"]["title"]))
        .replace("__TIMELINE_JSON__", json.dumps(tl, ensure_ascii=False))
    )
    out_path = proj_dir / "video.html"
    out_path.write_text(out_html, encoding="utf-8")
    print(f"Built {out_path} ({len(out_html)} bytes, total_duration={tl['total_duration']}s)")


if __name__ == "__main__":
    main()
