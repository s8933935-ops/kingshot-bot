#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build #1354 [MPT] Legion 1 vs #1416 [PHX] Legion 2 interactive Swordland League portal.

Generates:
  - web_apps/mpt_vs_phx_guide/index.html
  - web_apps/mpt_vs_phx_guide/robots.txt
  - web_apps/mpt_vs_phx_guide/assets/ (copied from web_apps/sgr_vs_wow_guide/assets)
  - data/swordland/1354_mpt_vs_1416_phx/README.md
"""
from __future__ import annotations

import html
import json
import pathlib
import re
import shutil
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data" / "swordland" / "1354_mpt_vs_1416_phx"
SCORES_PATH = DATA_DIR / "mpt_vs_phx_scores.json"
SRC_ASSETS_DIR = ROOT / "web_apps" / "sgr_vs_wow_guide" / "assets"
OUT_DIR = ROOT / "web_apps" / "mpt_vs_phx_guide"
README_PATH = DATA_DIR / "README.md"

FORBIDDEN_TOKENS = ("SGR", "WOW", "GOD", "898", "880", "913")


def sync_assets() -> set[str]:
    """Copy self-contained image assets into web_apps/mpt_vs_phx_guide/assets."""
    dst_assets = OUT_DIR / "assets"
    if not SRC_ASSETS_DIR.exists():
        raise RuntimeError(f"Source assets directory missing: {SRC_ASSETS_DIR}")
    shutil.copytree(SRC_ASSETS_DIR, dst_assets, dirs_exist_ok=True)
    return {p.relative_to(OUT_DIR).as_posix() for p in dst_assets.rglob("*") if p.is_file()}


def compute_tg_ref(kid: int) -> int:
    """Determine server-era reference Truegold tier (TG_REF) from Kingdom ID."""
    if kid <= 1000:
        return 8
    if kid <= 1250:
        return 7
    return 6


def compute_era_fat_warn(m: dict[str, Any], tg_ref: int) -> bool:
    """Server-era-adapted low-TG excess troop warning (reusable across kingdoms).

    - Main era or higher (tg >= tg_ref): never warned
    - Ace-class combat quality (pcs >= 600): never warned
    - Warned only if:
      * tg <= tg_ref - 2 and troop_M >= 150
      * tg == tg_ref - 1 and troop_M >= 200 and pcs is not None and pcs < 450
    """
    tg = int(m.get("tg") or 0)
    pcs = m.get("pcs")
    troop_m = float(m.get("troop_M") or 0.0)
    if tg >= tg_ref:
        return False
    if pcs is not None and pcs >= 600:
        return False
    if tg <= tg_ref - 2 and troop_m >= 150.0:
        return True
    if tg == tg_ref - 1 and troop_m >= 200.0 and pcs is not None and pcs < 450:
        return True
    return False


def _avg(vals: list[float]) -> float:
    return round(sum(vals) / len(vals), 1) if vals else 0.0


def summarize_slice(label: str, short_label: str, desc: str, rows: list[dict[str, Any]], tg_ref: int = 6) -> dict[str, Any]:
    """Compute canonical PvP two-axis summary matching pvp_two_axis_scorer.py with era-adapted FAT."""
    valid = sorted(
        [r for r in rows if r.get("pcs") is not None],
        key=lambda r: (r["pcs"], r.get("dtv") or 0.0, r.get("power_M") or 0.0),
        reverse=True,
    )
    tg_dist = {
        "tg8": sum(1 for r in rows if (r.get("tg") or 0) >= 8),
        "tg7": sum(1 for r in rows if (r.get("tg") or 0) == 7),
        "tg6": sum(1 for r in rows if (r.get("tg") or 0) == 6),
        "tg5": sum(1 for r in rows if (r.get("tg") or 0) == 5),
        "tg4m": sum(1 for r in rows if (r.get("tg") or 0) <= 4),
    }
    quads = {q: sum(1 for r in valid if r.get("quadrant") == q) for q in ("A", "B", "C", "D")}
    return {
        "label": label,
        "short_label": short_label,
        "desc": desc,
        "count": len(rows),
        "scored": len(valid),
        "avg_pcs": _avg([float(r["pcs"]) for r in valid]),
        "avg_pcs_top4": _avg([float(r["pcs"]) for r in valid[:4]]),
        "avg_pcs_5_10": _avg([float(r["pcs"]) for r in valid[4:10]]),
        "avg_pcs_11_plus": _avg([float(r["pcs"]) for r in valid[10:]]),
        "avg_dtv": _avg([float(r["dtv"]) for r in valid if r.get("dtv") is not None]),
        "total_troop_m": round(sum(float(r.get("troop_M") or 0.0) for r in valid), 1),
        "total_egc_m": round(sum(float(r.get("egc_M") or 0.0) for r in valid), 1),
        "fat_warn": sum(1 for r in valid if compute_era_fat_warn(r, tg_ref)),
        "tg_dist": tg_dist,
        "quads": quads,
    }


def compact_member(m: dict[str, Any], idx: int, tg_ref: int = 6) -> dict[str, Any]:
    """Extract only fields needed by the interactive simulator."""
    return {
        "uid": idx,
        "name": m["nick_name"],
        "power_M": m["power_M"],
        "stove_lv": m["stove_lv"],
        "tg": m["tg"],
        "pcs": m["pcs"],
        "pcs_joiner": m["pcs_joiner"],
        "dtv": m["dtv"],
        "troop_M": m["troop_M"],
        "egc_M": m["egc_M"],
        "quadrant": m["quadrant"],
        "fat_warn": compute_era_fat_warn(m, tg_ref),
        "flag": m["flag"],
    }


PORTAL_CSS = """
    :root {
      --bg-0: #090d16;
      --bg-1: #111827;
      --bg-card: rgba(20, 29, 47, 0.92);
      --bg-glass: rgba(15, 23, 42, 0.82);
      --border: rgba(245, 158, 11, 0.25);
      --border-strong: rgba(245, 158, 11, 0.55);
      --gold: #f59e0b;
      --gold-lt: #fde68a;
      --blue: #38bdf8;
      --blue-bg: rgba(56, 189, 248, 0.14);
      --purple: #a855f7;
      --purple-bg: rgba(168, 85, 247, 0.14);
      --red: #ef4444;
      --red-bg: rgba(239, 68, 68, 0.14);
      --green: #10b981;
      --green-bg: rgba(16, 185, 129, 0.14);
      --amber-bg: rgba(245, 158, 11, 0.14);
      --text: #f3f4f6;
      --muted: #9ca3af;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    html { scroll-behavior: smooth; }
    body {
      font-family: 'Noto Sans JP', sans-serif;
      background: var(--bg-0);
      color: var(--text);
      line-height: 1.7;
      background-image:
        radial-gradient(circle at 12% 15%, rgba(56, 189, 248, 0.11) 0%, transparent 42%),
        radial-gradient(circle at 88% 35%, rgba(168, 85, 247, 0.10) 0%, transparent 45%),
        radial-gradient(circle at 50% 85%, rgba(245, 158, 11, 0.08) 0%, transparent 45%);
      background-attachment: fixed;
    }
    code {
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      background: rgba(15, 23, 42, 0.85);
      border: 1px solid rgba(255, 255, 255, 0.12);
      padding: 1px 6px;
      border-radius: 6px;
      font-size: 0.84em;
      color: #bae6fd;
    }

    .top-nav {
      position: sticky;
      top: 0;
      z-index: 60;
      backdrop-filter: blur(12px);
      background: rgba(9, 13, 22, 0.92);
      border-bottom: 1px solid var(--border);
    }
    .top-nav-inner {
      max-width: 1200px;
      margin: 0 auto;
      padding: 9px 16px;
      display: flex;
      gap: 10px;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
    }
    .brand-tag { font-weight: 900; font-size: 0.92rem; color: var(--gold-lt); letter-spacing: 0.03em; }
    .nav-links { display: flex; gap: 6px; flex-wrap: wrap; }
    .nav-links a {
      color: var(--muted);
      text-decoration: none;
      font-size: 0.8rem;
      font-weight: 700;
      padding: 4px 10px;
      border-radius: 999px;
      border: 1px solid transparent;
      transition: 0.16s ease;
    }
    .nav-links a:hover {
      color: var(--gold-lt);
      border-color: var(--border-strong);
      background: rgba(245, 158, 11, 0.1);
    }

    .container { max-width: 1200px; margin: 0 auto; padding: 20px 16px 88px; }
    .hero {
      position: relative;
      border-radius: 20px;
      overflow: hidden;
      border: 1px solid var(--border-strong);
      margin-bottom: 28px;
      min-height: 360px;
      display: flex;
      align-items: flex-end;
      box-shadow: 0 20px 50px rgba(0, 0, 0, 0.55);
    }
    .hero-bg {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      object-fit: cover;
      object-position: center 35%;
      filter: brightness(0.60) saturate(1.12);
    }
    .hero-overlay {
      position: relative;
      z-index: 2;
      width: 100%;
      padding: 28px;
      background: linear-gradient(180deg, rgba(9, 13, 22, 0.15) 0%, rgba(9, 13, 22, 0.86) 52%, rgba(9, 13, 22, 0.97) 100%);
    }
    .pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 0.78rem;
      font-weight: 800;
      padding: 4px 12px;
      border-radius: 999px;
      background: rgba(245, 158, 11, 0.18);
      border: 1px solid var(--border-strong);
      color: var(--gold-lt);
      margin-bottom: 10px;
    }
    .hero h1 {
      font-size: clamp(1.45rem, 3.1vw, 2.25rem);
      font-weight: 900;
      line-height: 1.28;
      margin-bottom: 10px;
      text-shadow: 0 2px 12px rgba(0, 0, 0, 0.8);
    }
    .hero-sub { color: #d1d5db; font-size: 0.94rem; max-width: 900px; }
    .match-strip {
      margin-top: 18px;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(230px, 1fr));
      gap: 12px;
    }
    .match-box {
      background: rgba(15, 23, 42, 0.88);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px 14px;
    }
    .match-box.self { border-color: rgba(56, 189, 248, 0.6); }
    .match-box.opp { border-color: rgba(168, 85, 247, 0.6); }
    .match-box .lbl { font-size: 0.75rem; color: var(--muted); font-weight: 700; }
    .match-box .val { font-size: 1.12rem; font-weight: 900; margin-top: 2px; }

    section { margin-bottom: 44px; scroll-margin-top: 72px; }
    .sec-head {
      display: flex;
      align-items: center;
      gap: 10px;
      margin-bottom: 16px;
      padding-bottom: 8px;
      border-bottom: 1px solid var(--border);
      flex-wrap: wrap;
    }
    .sec-num {
      font-family: 'Cinzel', serif;
      font-size: 1.05rem;
      font-weight: 900;
      background: linear-gradient(135deg, #f59e0b, #b45309);
      color: #090d16;
      padding: 3px 11px;
      border-radius: 8px;
    }
    .sec-head h2 { font-size: clamp(1.16rem, 2.3vw, 1.52rem); font-weight: 900; }
    .card {
      background: var(--bg-card);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 18px;
      box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
    }
    .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(310px, 1fr)); gap: 16px; }
    .grid-3 { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 14px; }
    .grid-4 { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 12px; }
    .grid-2 > *, .grid-3 > *, .grid-4 > *, .kpi-grid > *, .glossary-grid > *, .dict-grid > * { min-width: 0; }

    /* Opponent preset switcher */
    .opp-preset-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
      background: rgba(15, 23, 42, 0.9);
      border: 1px solid rgba(168, 85, 247, 0.45);
      border-radius: 14px;
      padding: 12px 16px;
      margin-bottom: 16px;
    }
    .opp-preset-btns { display: flex; gap: 8px; flex-wrap: wrap; }
    .preset-opp-btn {
      padding: 7px 13px;
      border-radius: 10px;
      border: 1px solid rgba(168, 85, 247, 0.4);
      background: rgba(30, 27, 75, 0.55);
      color: #e9d5ff;
      font-size: 0.8rem;
      font-weight: 800;
      cursor: pointer;
      transition: 0.16s;
      font-family: inherit;
    }
    .preset-opp-btn:hover { background: rgba(168, 85, 247, 0.25); }
    .preset-opp-btn.active {
      background: linear-gradient(135deg, #a855f7, #7e22ce);
      color: #ffffff;
      border-color: #d8b4fe;
      box-shadow: 0 2px 12px rgba(168, 85, 247, 0.4);
    }

    .verdict-banner {
      border-radius: 14px;
      padding: 14px 18px;
      margin-bottom: 16px;
      border: 1px solid;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
    }
    .verdict-banner.win { background: rgba(16, 185, 129, 0.15); border-color: rgba(16, 185, 129, 0.55); }
    .verdict-banner.even { background: rgba(245, 158, 11, 0.15); border-color: rgba(245, 158, 11, 0.55); }
    .verdict-banner.danger { background: rgba(239, 68, 68, 0.16); border-color: rgba(239, 68, 68, 0.55); }
    .verdict-title { font-size: 1.05rem; font-weight: 900; }
    .verdict-sub { font-size: 0.85rem; color: #e5e7eb; margin-top: 2px; }

    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
      gap: 12px;
      margin-bottom: 18px;
    }
    .kpi {
      background: rgba(15, 23, 42, 0.88);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px 14px;
    }
    .kpi .k-lbl { font-size: 0.75rem; color: var(--muted); font-weight: 700; }
    .kpi .k-lbl-sub { display: block; font-size: 0.68rem; color: #7dd3fc; font-weight: 700; margin-top: 1px; }
    .th-sub { display: block; font-size: 0.64rem; color: #94a3b8; font-weight: 600; margin-top: 1px; }

    /* Onboarding 3-step card & simulator guide bar */
    .onboard-card {
      background: linear-gradient(135deg, rgba(14, 116, 144, 0.16), rgba(20, 29, 47, 0.94) 55%, rgba(245, 158, 11, 0.12));
      border: 1px solid rgba(56, 189, 248, 0.5);
      border-radius: 16px;
      padding: 16px 18px;
      margin-bottom: 26px;
      box-shadow: 0 10px 28px rgba(0, 0, 0, 0.35);
    }
    .onboard-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      flex-wrap: wrap;
      margin-bottom: 12px;
    }
    .onboard-head h2 { font-size: 1.02rem; font-weight: 900; color: var(--gold-lt); }
    .step-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 12px; }
    .step-box {
      background: rgba(9, 13, 22, 0.72);
      border: 1px solid rgba(255, 255, 255, 0.1);
      border-radius: 12px;
      padding: 12px 14px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 8px;
    }
    .step-badge {
      display: inline-block;
      font-size: 0.72rem;
      font-weight: 900;
      padding: 2px 9px;
      border-radius: 999px;
      background: rgba(56, 189, 248, 0.2);
      border: 1px solid rgba(56, 189, 248, 0.55);
      color: #7dd3fc;
      margin-bottom: 4px;
    }
    .step-box p { font-size: 0.82rem; color: #e5e7eb; line-height: 1.55; }
    .step-jump {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      align-self: flex-start;
      font-size: 0.75rem;
      font-weight: 800;
      color: var(--gold-lt);
      text-decoration: none;
      padding: 4px 10px;
      border-radius: 8px;
      background: rgba(245, 158, 11, 0.14);
      border: 1px solid rgba(245, 158, 11, 0.45);
      transition: 0.15s;
    }
    .step-jump:hover { background: var(--gold); color: #090d16; }

    .sim-guide-bar {
      background: rgba(15, 23, 42, 0.88);
      border: 1px solid rgba(245, 158, 11, 0.35);
      border-radius: 12px;
      padding: 10px 14px;
      margin-bottom: 12px;
      font-size: 0.79rem;
      color: #e5e7eb;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .legend-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
    .leg-dot {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      font-weight: 800;
      font-size: 0.75rem;
      padding: 2px 9px;
      border-radius: 999px;
    }
    .leg-blue { background: rgba(2, 132, 199, 0.28); border: 1px solid #38bdf8; color: #bae6fd; }
    .leg-amber { background: rgba(217, 119, 6, 0.28); border: 1px solid #f59e0b; color: #fde68a; }
    .leg-gray { background: rgba(71, 85, 105, 0.4); border: 1px solid #94a3b8; color: #e2e8f0; }
    .kpi .k-val { font-size: 1.24rem; font-weight: 900; color: var(--gold-lt); margin-top: 2px; }
    .kpi .k-sub { font-size: 0.76rem; color: #cbd5e1; margin-top: 3px; }
    .diff-pill {
      display: inline-block;
      font-size: 0.72rem;
      font-weight: 800;
      padding: 1px 7px;
      border-radius: 999px;
      margin-left: 4px;
      vertical-align: middle;
    }
    .diff-pos { background: rgba(16, 185, 129, 0.22); color: #6ee7b7; border: 1px solid rgba(16, 185, 129, 0.5); }
    .diff-neg { background: rgba(239, 68, 68, 0.22); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.5); }
    .diff-eq { background: rgba(148, 163, 184, 0.2); color: #cbd5e1; border: 1px solid rgba(148, 163, 184, 0.4); }

    .callout { border-radius: 14px; padding: 14px 16px; margin-bottom: 16px; border: 1px solid; }
    .callout.ok { background: var(--green-bg); border-color: rgba(16, 185, 129, 0.45); }
    .callout.ng { background: var(--red-bg); border-color: rgba(239, 68, 68, 0.45); }
    .callout.warn { background: var(--amber-bg); border-color: rgba(245, 158, 11, 0.45); }
    .callout.info { background: var(--blue-bg); border-color: rgba(56, 189, 248, 0.45); }
    .callout h3 { font-size: 1rem; font-weight: 900; margin-bottom: 6px; }
    .callout ul { padding-left: 18px; font-size: 0.89rem; }
    .callout li + li { margin-top: 4px; }

    /* Simulator Controls & Live Bar */
    .sim-dashboard {
      background: rgba(11, 17, 32, 0.94);
      border: 1px solid rgba(56, 189, 248, 0.45);
      border-radius: 14px;
      padding: 14px 16px;
      margin-bottom: 14px;
    }
    .sim-counters {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 12px;
      padding-bottom: 10px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    }
    .slot-meter {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      align-items: center;
    }
    .meter-chip {
      font-size: 0.84rem;
      font-weight: 900;
      padding: 5px 12px;
      border-radius: 10px;
      border: 1px solid;
    }
    .meter-active { background: rgba(56, 189, 248, 0.18); border-color: rgba(56, 189, 248, 0.6); color: #7dd3fc; }
    .meter-reserve { background: rgba(245, 158, 11, 0.18); border-color: rgba(245, 158, 11, 0.6); color: #fde68a; }
    .meter-out { background: rgba(148, 163, 184, 0.14); border-color: rgba(148, 163, 184, 0.35); color: #cbd5e1; }
    .sim-preset-row {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      align-items: center;
    }
    .action-btn {
      padding: 7px 12px;
      border-radius: 9px;
      border: 1px solid var(--border-strong);
      background: rgba(30, 41, 59, 0.9);
      color: #f8fafc;
      font-size: 0.78rem;
      font-weight: 800;
      cursor: pointer;
      transition: 0.15s;
      font-family: inherit;
    }
    .action-btn:hover { background: var(--gold); color: #090d16; border-color: var(--gold); }
    .action-btn.primary {
      background: linear-gradient(135deg, #0284c7, #0369a1);
      border-color: #38bdf8;
      color: #ffffff;
    }
    .action-btn.primary:hover { filter: brightness(1.15); }
    .action-btn.share {
      background: linear-gradient(135deg, #059669, #047857);
      border-color: #34d399;
      color: #ffffff;
    }
    .action-btn.share:hover { filter: brightness(1.15); }

    .sim-stats-strip {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 10px;
    }
    .mini-panel {
      background: rgba(15, 23, 42, 0.8);
      border: 1px solid rgba(255, 255, 255, 0.08);
      border-radius: 10px;
      padding: 9px 12px;
      font-size: 0.79rem;
    }
    .mini-panel .mp-title { font-size: 0.73rem; color: var(--gold-lt); font-weight: 800; margin-bottom: 5px; }
    .chip-wrap { display: flex; flex-wrap: wrap; gap: 5px; }

    .filter-bar { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-bottom: 12px; }
    .search-input {
      flex: 1 1 200px;
      min-width: 180px;
      padding: 8px 13px;
      border-radius: 10px;
      border: 1px solid var(--border-strong);
      background: #0b1120;
      color: var(--text);
      font-size: 0.88rem;
      font-family: inherit;
    }
    .sort-select {
      padding: 8px 12px;
      border-radius: 10px;
      border: 1px solid var(--border-strong);
      background: #0b1120;
      color: var(--text);
      font-size: 0.82rem;
      font-weight: 700;
      font-family: inherit;
      cursor: pointer;
    }
    .tab-btn {
      padding: 6px 11px;
      border-radius: 999px;
      border: 1px solid var(--border);
      background: rgba(15, 23, 42, 0.85);
      color: #d1d5db;
      font-size: 0.78rem;
      font-weight: 700;
      cursor: pointer;
      transition: 0.15s;
      font-family: inherit;
    }
    .tab-btn.active, .tab-btn:hover { background: var(--gold); color: #090d16; border-color: var(--gold); }

    /* Segmented 3-state button per player */
    .state-seg {
      display: inline-flex;
      border-radius: 8px;
      overflow: hidden;
      border: 1px solid rgba(255, 255, 255, 0.16);
      background: #0b1120;
    }
    .seg-btn {
      border: none;
      background: transparent;
      color: #94a3b8;
      font-size: 0.72rem;
      font-weight: 800;
      padding: 5px 8px;
      cursor: pointer;
      transition: 0.12s;
      font-family: inherit;
      white-space: nowrap;
    }
    .seg-btn:hover { color: #ffffff; background: rgba(255, 255, 255, 0.08); }
    .seg-btn.is-active { background: #0284c7; color: #ffffff; }
    .seg-btn.is-reserve { background: #d97706; color: #090d16; }
    .seg-btn.is-out { background: #475569; color: #f8fafc; }

    .table-wrap { overflow-x: auto; border-radius: 12px; border: 1px solid var(--border); max-height: 680px; overflow-y: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 0.84rem; min-width: 820px; }
    th, td { padding: 8px 9px; text-align: left; border-bottom: 1px solid rgba(255, 255, 255, 0.06); vertical-align: middle; }
    th {
      position: sticky;
      top: 0;
      z-index: 5;
      background: rgba(15, 23, 42, 0.98);
      color: var(--gold-lt);
      font-weight: 800;
      font-size: 0.76rem;
      white-space: nowrap;
    }
    tr.row-active td { background: rgba(56, 189, 248, 0.04); }
    tr.row-reserve td { background: rgba(245, 158, 11, 0.03); }
    tr.row-out td { opacity: 0.62; }
    tr:hover td { background: rgba(255, 255, 255, 0.06); opacity: 1; }

    .badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.71rem; font-weight: 800; white-space: nowrap; }
    .b-band1 { background: rgba(56, 189, 248, 0.22); color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.5); }
    .b-band2 { background: rgba(16, 185, 129, 0.22); color: #6ee7b7; border: 1px solid rgba(16, 185, 129, 0.5); }
    .b-band3 { background: rgba(168, 85, 247, 0.22); color: #d8b4fe; border: 1px solid rgba(168, 85, 247, 0.5); }
    .b-band4 { background: rgba(245, 158, 11, 0.22); color: #fcd34d; border: 1px solid rgba(245, 158, 11, 0.5); }
    .b-band5 { background: rgba(239, 68, 68, 0.22); color: #fca5a5; border: 1px solid rgba(239, 68, 68, 0.5); }
    .b-muted { background: rgba(148, 163, 184, 0.16); color: #cbd5e1; border: 1px solid rgba(148, 163, 184, 0.35); }

    .toast-box {
      position: fixed;
      bottom: 22px;
      right: 22px;
      z-index: 999;
      max-width: 380px;
      padding: 12px 16px;
      border-radius: 12px;
      font-size: 0.84rem;
      font-weight: 800;
      box-shadow: 0 12px 30px rgba(0, 0, 0, 0.65);
      border: 1px solid var(--border-strong);
      background: rgba(15, 23, 42, 0.96);
      color: #f8fafc;
      opacity: 0;
      transform: translateY(14px);
      pointer-events: none;
      transition: 0.22s ease;
    }
    .toast-box.show { opacity: 1; transform: translateY(0); }
    .toast-box.warn { border-color: #ef4444; background: rgba(69, 10, 10, 0.96); color: #fecaca; }
    .toast-box.ok { border-color: #10b981; background: rgba(6, 78, 59, 0.96); color: #d1fae5; }

    /* UI shots, heroes, map, glossary (consistent with portal design) */
    .ui-shot {
      background: rgba(11, 17, 32, 0.9);
      border: 1px solid var(--border);
      border-radius: 14px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }
    .ui-shot > img { width: 100%; max-height: 300px; object-fit: contain; background: #060911; display: block; }
    .ui-shot .cap img { width: 18px; height: 18px; display: inline-block; vertical-align: text-bottom; }
    .ui-shot .cap { padding: 10px 12px; font-size: 0.82rem; color: #d1d5db; border-top: 1px solid rgba(255, 255, 255, 0.06); }
    .ui-tag { display: inline-block; font-size: 0.68rem; font-weight: 800; padding: 1px 7px; border-radius: 6px; margin-right: 6px; vertical-align: middle; }
    .tag-real { background: rgba(16, 185, 129, 0.2); color: #6ee7b7; border: 1px solid rgba(16, 185, 129, 0.45); }
    .tag-gen { background: rgba(168, 85, 247, 0.2); color: #d8b4fe; border: 1px solid rgba(168, 85, 247, 0.45); }

    .hero-strip { display: grid; grid-template-columns: repeat(auto-fill, minmax(112px, 1fr)); gap: 10px; margin-top: 10px; }
    .hero-chip {
      background: rgba(15, 23, 42, 0.95);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 8px;
      text-align: center;
    }
    .hero-chip.ban { border-color: rgba(239, 68, 68, 0.65); background: rgba(127, 29, 29, 0.25); }
    .hero-chip.limit { border-color: rgba(245, 158, 11, 0.65); background: rgba(120, 53, 15, 0.25); }
    .hero-chip img { width: 60px; height: 60px; border-radius: 10px; object-fit: cover; border: 2px solid rgba(255, 255, 255, 0.15); }
    .hero-chip .h-name { font-size: 0.8rem; font-weight: 800; margin-top: 4px; }
    .hero-chip .h-eff { font-size: 0.7rem; color: var(--muted); line-height: 1.3; margin-top: 2px; }

    .map-board-wrap { position: relative; border-radius: 16px; overflow: hidden; border: 1px solid var(--border-strong); background: #060911; }
    .map-board-wrap img.base { width: 100%; display: block; filter: brightness(0.84); }
    .map-svg-overlay { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
    .map-pin { position: absolute; transform: translate(-50%, -50%); display: flex; flex-direction: column; align-items: center; cursor: pointer; transition: transform 0.16s ease; }
    .map-pin:hover { transform: translate(-50%, -50%) scale(1.1); z-index: 10; }
    .map-pin img { width: clamp(28px, 4.4vw, 50px); height: clamp(28px, 4.4vw, 50px); object-fit: contain; filter: drop-shadow(0 3px 8px rgba(0,0,0,0.9)); }
    .map-pin .m-lbl {
      margin-top: 1px;
      padding: 1px 6px;
      border-radius: 6px;
      font-size: clamp(0.6rem, 1.05vw, 0.76rem);
      font-weight: 900;
      background: rgba(9, 13, 22, 0.9);
      border: 1px solid rgba(245, 158, 11, 0.55);
      color: #fef08a;
      white-space: nowrap;
    }
    .map-pin.priority .m-lbl { background: rgba(14, 116, 144, 0.95); border-color: #38bdf8; color: #ffffff; }
    .bell-emblem {
      width: clamp(28px, 4.4vw, 46px);
      height: clamp(28px, 4.4vw, 46px);
      border-radius: 50%;
      background: radial-gradient(circle at 32% 30%, #38bdf8, #0e7490 70%, #082f49);
      border: 2px solid #fde68a;
      display: grid;
      place-items: center;
      font-size: clamp(14px, 2.2vw, 22px);
      box-shadow: 0 3px 12px rgba(56, 189, 248, 0.55);
    }
    .phase-detail-box { margin-top: 12px; padding: 12px 14px; border-radius: 12px; background: rgba(15, 23, 42, 0.9); border: 1px solid var(--border); font-size: 0.88rem; }

    .th-help { color: var(--gold-lt); text-decoration: none; display: inline-flex; align-items: center; gap: 4px; }
    .th-help:hover { color: #38bdf8; text-decoration: underline; }
    .q-dot {
      display: inline-grid;
      place-items: center;
      width: 15px;
      height: 15px;
      border-radius: 50%;
      font-size: 0.65rem;
      font-weight: 900;
      background: rgba(56, 189, 248, 0.22);
      border: 1px solid rgba(56, 189, 248, 0.6);
      color: #bae6fd;
    }
    .glossary-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 14px; }
    .term-card {
      background: rgba(15, 23, 42, 0.92);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 15px 16px;
      scroll-margin-top: 72px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .term-card .t-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
    .term-card .t-title { font-size: 1.02rem; font-weight: 900; color: var(--gold-lt); }
    .term-card .t-range {
      font-size: 0.72rem;
      font-weight: 800;
      padding: 2px 8px;
      border-radius: 999px;
      background: rgba(56, 189, 248, 0.14);
      border: 1px solid rgba(56, 189, 248, 0.4);
      color: #7dd3fc;
    }
    .term-card .t-easy {
      font-size: 0.85rem;
      color: #f3f4f6;
      background: rgba(30, 41, 59, 0.72);
      border-left: 3px solid var(--gold);
      padding: 7px 10px;
      border-radius: 6px;
    }
    .term-card .t-formula {
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.76rem;
      line-height: 1.55;
      color: #bae6fd;
      background: #060911;
      border: 1px solid rgba(56, 189, 248, 0.25);
      border-radius: 8px;
      padding: 8px 10px;
      overflow-x: auto;
    }
    .term-card .t-use { font-size: 0.82rem; color: #d1d5db; }
    .dict-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(235px, 1fr)); gap: 10px; margin-top: 14px; }
    .dict-item { background: rgba(15, 23, 42, 0.78); border: 1px solid rgba(255, 255, 255, 0.1); border-radius: 12px; padding: 11px 13px; font-size: 0.8rem; color: #d1d5db; }
    .dict-item > strong:first-child { display: block; color: var(--gold-lt); font-size: 0.86rem; margin-bottom: 3px; }
    .fac-card {
      display: flex;
      gap: 12px;
      align-items: center;
      background: rgba(15, 23, 42, 0.86);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 10px 12px;
    }
    .fac-card img { width: 58px; height: 58px; object-fit: contain; flex-shrink: 0; border-radius: 8px; background: #080c15; }
    .fac-card h4 { font-size: 0.9rem; font-weight: 900; color: var(--gold-lt); }
    .fac-card p { font-size: 0.78rem; color: #d1d5db; margin-top: 2px; }
    footer { border-top: 1px solid var(--border); padding-top: 20px; margin-top: 40px; font-size: 0.8rem; color: var(--muted); }

    @media (max-width: 640px) {
      .top-nav-inner { padding: 8px 12px; gap: 6px; }
      .nav-links { flex-wrap: nowrap; overflow-x: auto; max-width: 100%; padding-bottom: 4px; }
      .nav-links a { white-space: nowrap; flex: 0 0 auto; font-size: 0.75rem; padding: 4px 8px; }
      .hero-overlay { padding: 18px; }
      .grid-2, .grid-3, .glossary-grid { grid-template-columns: 1fr; }
    }
"""


def build_portal(scores: dict[str, Any]) -> str:
    self_all_raw = scores["self_all"]
    opp_all_raw = scores["opp_all"]
    meta = scores.get("match_meta", {})
    self_kid = int(meta.get("self_kid", 1354))
    tg_ref = compute_tg_ref(self_kid)

    # Sort MPT all 75: scored by (pcs, dtv, power_M) desc, then Flag D by power_M desc
    mpt_sorted = sorted(
        self_all_raw,
        key=lambda r: (
            1 if r.get("pcs") is not None else 0,
            r.get("pcs") or -1,
            r.get("dtv") or -1.0,
            r.get("power_M") or 0.0,
        ),
        reverse=True,
    )
    mpt_payload = [compact_member(m, idx, tg_ref) for idx, m in enumerate(mpt_sorted)]

    # Build the 3 opponent presets with identical canonical math + era-adapted FAT
    opp_presets = {
        "std": summarize_slice(
            "#1416 [PHX] 軍団2 標準想定 (#31〜#60)",
            "PHX 軍団2 (#31-60)",
            "PHX総戦力31〜60位帯の標準的な軍団2編成。MPT初期30名が全指標で大幅優位。",
            opp_all_raw[30:60],
            tg_ref=tg_ref,
        ),
        "mid": summarize_slice(
            "#1416 [PHX] 中堅・混成警戒 (#16〜#45)",
            "PHX 混成警戒 (#16-45)",
            "軍団1の中堅層（16〜30位）が軍団2へ一部下りてきた混成パターン。世代補正の実効耐久(EGC)が拮抗するため陣形とTG6/7純化が鍵。",
            opp_all_raw[15:45],
            tg_ref=tg_ref,
        ),
        "alert": summarize_slice(
            "#1416 [PHX] 軍団1 フル主力警戒 (#1〜#30)",
            "PHX 主力警戒 (#1-30)",
            "最悪ケース：Count Chocula (PCS 957/TG8) らPHX軍団1主力が紛れ込んだ場合。正面激突を避け外周＆50%輜重ハイスト徹底。",
            scores["opp_top30_alert"]["top_roster"],
            tg_ref=tg_ref,
        ),
    }

    opp_l2_top10 = [compact_member(m, idx, tg_ref) for idx, m in enumerate(scores["opp_legion2_std"]["top_roster"][:10])]
    opp_alert_top5 = [compact_member(m, idx, tg_ref) for idx, m in enumerate(scores["opp_top30_alert"]["top_roster"][:5])]

    phase_arrows = {
        "p1": [
            {"x1": 95, "y1": 255, "x2": 305, "y2": 82, "lx": 165, "ly": 128, "color": "#38bdf8", "label": "班①② 鐘楼最優先"},
            {"x1": 105, "y1": 315, "x2": 615, "y2": 488, "lx": 170, "ly": 435, "color": "#f59e0b", "label": "班①② 王立厩舎へ"},
            {"x1": 95, "y1": 275, "x2": 215, "y2": 232, "lx": 130, "ly": 220, "color": "#a855f7", "label": "班③ 西・聖域"},
            {"x1": 95, "y1": 305, "x2": 185, "y2": 335, "lx": 115, "ly": 388, "color": "#10b981", "label": "班④⑤ 修道院展開"},
        ],
        "p2": [
            {"x1": 295, "y1": 240, "x2": 455, "y2": 275, "lx": 370, "ly": 295, "color": "#38bdf8", "label": "班① 祭壇ダブル集結"},
            {"x1": 375, "y1": 80, "x2": 468, "y2": 128, "lx": 500, "ly": 42, "color": "#38bdf8", "label": "②傭兵(15:00開放)"},
            {"x1": 255, "y1": 355, "x2": 458, "y2": 425, "lx": 195, "ly": 465, "color": "#f59e0b", "label": "③教化 +15%(15:00)"},
            {"x1": 675, "y1": 460, "x2": 735, "y2": 375, "lx": 865, "ly": 395, "color": "#10b981", "label": "班③④ 東聖域・圧迫"},
        ],
        "p3": [
            {"x1": 540, "y1": 285, "x2": 695, "y2": 335, "lx": 605, "ly": 228, "color": "#ef4444", "label": "高蓄積拠点を強襲"},
            {"x1": 680, "y1": 460, "x2": 765, "y2": 275, "lx": 865, "ly": 305, "color": "#f59e0b", "label": "50%輜重ハイスト回収"},
            {"x1": 785, "y1": 440, "x2": 675, "y2": 405, "lx": 835, "ly": 468, "color": "#10b981", "label": "班⑤ 地下貯蔵庫1兵回収"},
        ],
    }

    phase_descs = {
        "p1": "<strong>Phase 1（経過0:00〜15:00｜ゲーム内残り 60:00〜45:00）初動制圧</strong>：班①（主砲5名）＋班②（TG7/TG6精鋭）で上ルート <strong>⑦ 鐘楼（占領時間-50%）</strong> と右下 <strong>⑥ 王立厩舎（移転CD-50%）</strong> を最優先確保。標準軍団2相手なら班③④で東西の聖域・修道院まで同時に押し広げて序盤から大差をつけます。",
        "p2": "<strong>Phase 2（経過15:00〜40:00｜残り 45:00〜20:00）中央開放＆正面押し切り</strong>：<strong>① 聖剣祭壇・② 傭兵駐屯地・③ 教化の間</strong> が同時開放！主砲エース（初期：<code>あーりー</code> / <code>ゴリ子</code> / <code>よつば社長</code> / <code>Lets 砲台</code> / <code>オレンジ</code>）の同時集結で <strong>教化の間(+15%) → 聖剣祭壇</strong> を制圧。万一PHX軍団1のTG8クジラ（<code>Count Chocula</code> 等）が混入していたら、その1拠点だけは正面衝突を避け他10拠点で押し切ります（<strong>※残り22:00以降は12分退場禁止</strong>）。",
        "p3": "<strong>Phase 3（経過40:00〜60:00｜残り 20:00〜00:00）50%エスクロー輜重ハイスト＆得失点差最大化</strong>：敵が長く保持してポイントが溜まった拠点へ班①がラスト集結を叩き込み、落城と同時に飛び散る <strong>保有50%の輜重箱</strong> を班④⑤が王立厩舎バフ（移転5分）で根こそぎ回収！リーグ昇格順位に関わる<strong>得失点差</strong>を最後まで1点でも伸ばし切ります。",
    }

    self_flags = scores["self_top30"]["flags_all"]
    opp_flags = scores["opp_top30_alert"]["flags_all"]
    gen_at = scores.get("generated_at", "2026-11-30")

    def hero_chip(slug: str, name: str, eff: str, cls: str = "") -> str:
        c = f"hero-chip {cls}".strip()
        style = ' style="color:#fcd34d"' if cls == "limit" else (' style="color:#fca5a5"' if cls == "ban" else "")
        return (
            f'<div class="{c}"><img src="assets/heroes/{slug}.png" alt="{html.escape(name)}">'
            f'<div class="h-name">{html.escape(name)}</div>'
            f'<div class="h-eff"{style}>{html.escape(eff)}</div></div>'
        )

    atk_heroes = "\n".join([
        hero_chip("chenko", "チェンコ", "確定 殺傷+25%"),
        hero_chip("yeonwoo", "インウー", "確定 殺傷+25%"),
        hero_chip("amane", "アマネ", "確定 攻撃+25%"),
        hero_chip("margot", "マーゴ", "確定 攻撃+25%"),
        hero_chip("vivian", "ヴィヴィアン", "敵被ダメ+25%"),
        hero_chip("hilde", "ヒルダ", "攻撃+10%/防御+15%"),
        hero_chip("petra", "ペトラ ⚠", "1集結1名のみ（確率50%被ダメ+50%）", "limit"),
    ])
    def_heroes = "\n".join([
        hero_chip("gordon", "ゴードン", "味方体力+25%"),
        hero_chip("howard", "ハワード", "被ダメ-20%"),
        hero_chip("saul", "サウル", "防御+10%/HP+15%（防衛向け）"),
        hero_chip("eric", "エリック", "敵攻撃-20%（防衛向け）"),
        hero_chip("fahd", "ファハド", "敵与ダメ-20%（防衛向け）"),
    ])
    ban_heroes = "\n".join([
        hero_chip("long-fei", "ロン・フェイ", "攻撃集結 NG", "ban"),
        hero_chip("jabel", "ジェイブル", "確率発動で枠汚染", "ban"),
        hero_chip("helga", "ヘルガ", "合流時 NG", "ban"),
        hero_chip("zoe", "ゾーイ", "確率・枠潰し", "ban"),
        hero_chip("sophia", "ソフィア", "合流時 NG", "ban"),
    ])

    def safe_json(obj: object) -> str:
        return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")

    js_data = f"""
    const SELF_KID = {self_kid};
    const MPT_ALL = {safe_json(mpt_payload)};
    const OPP_PRESETS = {safe_json(opp_presets)};
    const OPP_L2_TOP10 = {safe_json(opp_l2_top10)};
    const OPP_ALERT_TOP5 = {safe_json(opp_alert_top5)};
    const PHASE_ARROWS = {safe_json(phase_arrows)};
    const PHASE_DESCS = {safe_json(phase_descs)};
    """

    interactive_js = r"""
    const STORAGE_KEY = 'mpt_vs_phx_roster_v1';
    const MAX_ACTIVE = 30;
    const MAX_RESERVE = 20;

    function computeTgRef(kid) {
      if (kid <= 1000) return 8;
      if (kid <= 1250) return 7;
      return 6;
    }

    const TG_REF = computeTgRef(SELF_KID);

    function computeEraFatWarn(m, tgRef = TG_REF) {
      const tg = Number(m.tg || 0);
      const pcs = m.pcs;
      const troopM = Number(m.troop_M || 0);
      if (tg >= tgRef) return false;
      if (pcs !== null && pcs !== undefined && pcs >= 600) return false;
      if (tg <= tgRef - 2 && troopM >= 150) return true;
      if (tg === tgRef - 1 && troopM >= 200 && pcs !== null && pcs !== undefined && pcs < 450) return true;
      return false;
    }

    // statusMap: uid -> 'active' | 'reserve' | 'out'
    let statusMap = {};
    let currentOppKey = 'std';
    let currentStatusFilter = 'all';
    let currentBandFilter = 'all';
    let currentSort = 'pcs';
    let currentPhase = 'p1';
    let pcsChart = null;
    let troopChart = null;
    let toastTimer = null;

    function esc(s) {
      return String(s).replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
    }

    function showToast(msg, type = 'ok') {
      const box = document.getElementById('toastBox');
      box.textContent = msg;
      box.className = 'toast-box show ' + type;
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => { box.classList.remove('show'); }, 3200);
    }

    function buildDefaultStatusMap() {
      const map = {};
      MPT_ALL.forEach((m, idx) => {
        if (idx < MAX_ACTIVE) map[m.uid] = 'active';
        else if (idx < MAX_ACTIVE + MAX_RESERVE) map[m.uid] = 'reserve';
        else map[m.uid] = 'out';
      });
      return map;
    }

    function applyPreset(mode) {
      const sorted = [...MPT_ALL];
      if (mode === 'pcs') {
        sorted.sort((a, b) => ((b.pcs !== null) - (a.pcs !== null)) || ((b.pcs ?? -1) - (a.pcs ?? -1)) || ((b.dtv ?? -1) - (a.dtv ?? -1)) || (b.power_M - a.power_M));
      } else if (mode === 'tg') {
        sorted.sort((a, b) => (b.tg - a.tg) || ((b.pcs ?? -1) - (a.pcs ?? -1)) || ((b.dtv ?? -1) - (a.dtv ?? -1)) || (b.power_M - a.power_M));
      } else if (mode === 'dtv') {
        sorted.sort((a, b) => ((b.dtv ?? -1) - (a.dtv ?? -1)) || ((b.troop_M ?? -1) - (a.troop_M ?? -1)) || ((b.pcs ?? -1) - (a.pcs ?? -1)) || (b.power_M - a.power_M));
      }
      const next = {};
      sorted.forEach((m, idx) => {
        if (idx < MAX_ACTIVE) next[m.uid] = 'active';
        else if (idx < MAX_ACTIVE + MAX_RESERVE) next[m.uid] = 'reserve';
        else next[m.uid] = 'out';
      });
      statusMap = next;
      saveState();
      recalcAndRenderAll();
      const labels = { pcs: '⭐ PCS上位30名', tg: '🔥 TG優先30名', dtv: '🛡️ 兵力(DTV)優先30名' };
      showToast(`${labels[mode]} プリセットを適用しました`, 'ok');
    }

    function resetRoster() {
      statusMap = buildDefaultStatusMap();
      try {
        if (window.location.hash.startsWith('#roster=')) {
          window.history.replaceState(null, '', window.location.pathname + window.location.search);
        }
      } catch (e) {}
      saveState();
      recalcAndRenderAll();
      showToast('↺ 初期編成（PCS上位30名＋控え20名）へリセットしました', 'ok');
    }

    function encodeRosterHash() {
      // Compact encoding using 0-based indices into MPT_ALL (0..74)
      const actIdx = [];
      const resIdx = [];
      MPT_ALL.forEach((m, idx) => {
        const st = statusMap[m.uid];
        if (st === 'active') actIdx.push(idx.toString(36));
        else if (st === 'reserve') resIdx.push(idx.toString(36));
      });
      return 'a=' + actIdx.join(',') + '&r=' + resIdx.join(',');
    }

    function decodeRosterHash(hashStr) {
      if (!hashStr || !hashStr.startsWith('#roster=')) return null;
      try {
        const payload = decodeURIComponent(hashStr.slice('#roster='.length));
        const params = new URLSearchParams(payload);
        const aRaw = (params.get('a') || '').split(',').filter(Boolean);
        const rRaw = (params.get('r') || '').split(',').filter(Boolean);
        const next = {};
        MPT_ALL.forEach(m => { next[m.uid] = 'out'; });
        let aCnt = 0, rCnt = 0;
        aRaw.forEach(tok => {
          const i = parseInt(tok, 36);
          if (!Number.isNaN(i) && i >= 0 && i < MPT_ALL.length && aCnt < MAX_ACTIVE) {
            next[MPT_ALL[i].uid] = 'active';
            aCnt++;
          }
        });
        rRaw.forEach(tok => {
          const i = parseInt(tok, 36);
          if (!Number.isNaN(i) && i >= 0 && i < MPT_ALL.length && next[MPT_ALL[i].uid] === 'out' && rCnt < MAX_RESERVE) {
            next[MPT_ALL[i].uid] = 'reserve';
            rCnt++;
          }
        });
        if (aCnt === 0 && rCnt === 0) return null;
        return next;
      } catch (e) {
        return null;
      }
    }

    function copyShareUrl() {
      const encoded = encodeRosterHash();
      const url = window.location.origin + window.location.pathname + window.location.search + '#roster=' + encodeURIComponent(encoded);
      try { window.history.replaceState(null, '', '#roster=' + encodeURIComponent(encoded)); } catch (e) {}
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(() => {
          showToast('🔗 現在の30枠＋控え編成の共有URLをコピーしました！', 'ok');
        }).catch(() => {
          window.prompt('以下の共有URLをコピーしてください:', url);
        });
      } else {
        window.prompt('以下の共有URLをコピーしてください:', url);
      }
    }

    function saveState() {
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify({ statusMap, oppKey: currentOppKey }));
      } catch (e) {}
    }

    function loadInitialState() {
      const fromHash = decodeRosterHash(window.location.hash);
      if (fromHash) {
        statusMap = fromHash;
        showToast('🔗 共有URLからカスタム編成を復元しました', 'ok');
        return;
      }
      try {
        const raw = localStorage.getItem(STORAGE_KEY);
        if (raw) {
          const parsed = JSON.parse(raw);
          if (parsed && parsed.statusMap) {
            const validUids = new Set(MPT_ALL.map(m => m.uid));
            const next = {};
            let aCnt = 0, rCnt = 0;
            MPT_ALL.forEach(m => {
              const st = parsed.statusMap[m.uid];
              if (st === 'active' && aCnt < MAX_ACTIVE) { next[m.uid] = 'active'; aCnt++; }
              else if (st === 'reserve' && rCnt < MAX_RESERVE) { next[m.uid] = 'reserve'; rCnt++; }
              else { next[m.uid] = 'out'; }
            });
            statusMap = next;
            if (parsed.oppKey && OPP_PRESETS[parsed.oppKey]) currentOppKey = parsed.oppKey;
            return;
          }
        }
      } catch (e) {}
      statusMap = buildDefaultStatusMap();
    }

    function setMemberStatus(uid, targetStatus) {
      const prev = statusMap[uid];
      if (prev === targetStatus) return;
      const counts = getCounts();
      if (targetStatus === 'active' && counts.active >= MAX_ACTIVE) {
        showToast(`⚠ 参戦枠は最大 ${MAX_ACTIVE} 名までです。先に他メンバーを「控え」または「不参加」に変更してください。`, 'warn');
        return;
      }
      if (targetStatus === 'reserve' && counts.reserve >= MAX_RESERVE) {
        showToast(`⚠ 控え枠は最大 ${MAX_RESERVE} 名までです。先に他の控えメンバーを「不参加」等に変更してください。`, 'warn');
        return;
      }
      statusMap[uid] = targetStatus;
      saveState();
      recalcAndRenderAll();
    }

    function getCounts() {
      let active = 0, reserve = 0, out = 0;
      MPT_ALL.forEach(m => {
        const st = statusMap[m.uid];
        if (st === 'active') active++;
        else if (st === 'reserve') reserve++;
        else out++;
      });
      return { active, reserve, out };
    }

    // Automatic MPT Band 1..5 assignment for active members
    function assignBands(activeMembers) {
      const sorted = [...activeMembers].sort((a, b) =>
        ((b.pcs !== null) - (a.pcs !== null)) ||
        ((b.pcs ?? -1) - (a.pcs ?? -1)) ||
        ((b.dtv ?? -1) - (a.dtv ?? -1)) ||
        (b.power_M - a.power_M)
      );
      const bandMap = {};
      const bandMembers = { band1: [], band2: [], band3: [], band4: [], band5: [] };
      sorted.forEach((m, idx) => {
        let bid = 'band5';
        if (idx < 5) {
          bid = 'band1';
        } else if (m.tg >= 6 && (m.dtv || 0) >= 60) {
          bid = 'band2';
        } else if (m.tg >= 6) {
          bid = 'band3';
        } else if (m.tg === 5 && (m.dtv || 0) >= 50) {
          bid = 'band4';
        } else {
          bid = 'band5';
        }
        bandMap[m.uid] = { bid, activeRank: idx + 1 };
        bandMembers[bid].push(m);
      });
      return { bandMap, bandMembers, sortedActive: sorted };
    }

    const BAND_META = {
      band1: {
        label: '班① 主砲エース',
        mission: '聖剣祭壇・教化の間・鐘楼の主砲＆防衛リーダー核。ダブル集結で相手拠点を正面突破。'
      },
      band2: {
        label: '班② TG7/TG6精鋭合流',
        mission: '班①への最優先攻撃/防衛ジョイナー（TG6以上・DTV60+）。主力拠点の兵質と耐久を支える中核。'
      },
      band3: {
        label: '班③ TG6中堅・遊撃',
        mission: '東西聖域・修道院の制圧＆主力駐屯の空き枠穴埋め。兵力消耗時は12分回復を活用。'
      },
      band4: {
        label: '班④ TG5主力・別レーン',
        mission: '別レーン修道院の多面展開・おとり集結・敵後方圧迫＆終盤50%輜重ハイスト要員。'
      },
      band5: {
        label: '班⑤ 遊撃・輜重回収',
        mission: '空き修道院即踏み・地下貯蔵庫1兵採集・50%輜重ハイスト回収に特化し得失点差を稼ぐ。'
      }
    };

    function roundHalfEven1(x) {
      const scaled = x * 10;
      const fl = Math.floor(scaled);
      const diff = scaled - fl;
      if (Math.abs(diff - 0.5) < 1e-9) {
        return (fl % 2 === 0 ? fl : fl + 1) / 10;
      }
      return Math.round(scaled) / 10;
    }

    function computeSelfStats(activeMembers) {
      const valid = [...activeMembers]
        .filter(m => m.pcs !== null)
        .sort((a, b) => (b.pcs - a.pcs) || ((b.dtv || 0) - (a.dtv || 0)) || (b.power_M - a.power_M));
      const avg = arr => arr.length ? roundHalfEven1(arr.reduce((s, v) => s + v, 0) / arr.length) : 0;
      const sum1 = arr => roundHalfEven1(arr.reduce((s, v) => s + v, 0));
      const tgDist = {
        tg7: activeMembers.filter(m => m.tg >= 7).length,
        tg6: activeMembers.filter(m => m.tg === 6).length,
        tg5: activeMembers.filter(m => m.tg === 5).length,
        tg4m: activeMembers.filter(m => m.tg <= 4).length
      };
      const quads = {
        A: valid.filter(m => m.quadrant === 'A').length,
        B: valid.filter(m => m.quadrant === 'B').length,
        C: valid.filter(m => m.quadrant === 'C').length,
        D: valid.filter(m => m.quadrant === 'D').length
      };
      return {
        count: activeMembers.length,
        scored: valid.length,
        avg_pcs: avg(valid.map(m => m.pcs)),
        avg_pcs_top4: avg(valid.slice(0, 4).map(m => m.pcs)),
        avg_pcs_5_10: avg(valid.slice(4, 10).map(m => m.pcs)),
        avg_pcs_11_plus: avg(valid.slice(10).map(m => m.pcs)),
        avg_dtv: avg(valid.filter(m => m.dtv !== null).map(m => m.dtv)),
        total_troop_m: sum1(valid.map(m => m.troop_M || 0)),
        total_egc_m: sum1(valid.map(m => m.egc_M || 0)),
        fat_warn: valid.filter(m => computeEraFatWarn(m, TG_REF)).length,
        tgDist,
        quads
      };
    }

    function diffBadge(selfVal, oppVal, suffix = '') {
      const d = Math.round((selfVal - oppVal) * 10) / 10;
      if (d > 0) return `<span class="diff-pill diff-pos">+${d.toLocaleString()}${suffix}</span>`;
      if (d < 0) return `<span class="diff-pill diff-neg">${d.toLocaleString()}${suffix}</span>`;
      return `<span class="diff-pill diff-eq">±0${suffix}</span>`;
    }

    function renderKpisAndVerdict(stats, opp) {
      document.getElementById('oppPresetDesc').textContent = opp.desc;
      document.getElementById('heroOppVal').textContent = opp.short_label;
      document.getElementById('heroOppSub').textContent = `PCS ${opp.avg_pcs} / Top4 ${opp.avg_pcs_top4} / EGC ${opp.total_egc_m.toLocaleString()}M`;
      document.getElementById('heroSelfSub').textContent = `参戦 ${stats.count}/30名｜平均PCS ${stats.avg_pcs}｜EGC ${stats.total_egc_m.toLocaleString()}M`;

      // Dynamic Verdict
      const pcsDiff = Math.round((stats.avg_pcs - opp.avg_pcs) * 10) / 10;
      const egcRatio = opp.total_egc_m > 0 ? stats.total_egc_m / opp.total_egc_m : 1;
      const vBox = document.getElementById('verdictBanner');
      const vTitle = document.getElementById('verdictTitle');
      const vSub = document.getElementById('verdictSub');

      if (stats.count < 20) {
        vBox.className = 'verdict-banner even';
        vTitle.textContent = `⚠ 参戦人数不足（現在 ${stats.count} / 30名）`;
        vSub.textContent = `下のシミュレーターで参戦枠を30名近くまで割り当てると、正確な勝敗診断とEGC比較が表示されます。`;
      } else if (pcsDiff >= 25 && egcRatio >= 1.15) {
        vBox.className = 'verdict-banner win';
        vTitle.textContent = `🟢 戦力診断：MPT 大幅優位（平均PCS ${pcsDiff >= 0 ? '+' : ''}${pcsDiff} / EGC ${(egcRatio * 100).toFixed(0)}%）`;
        vSub.textContent = `正面火力・兵量・TG実効戦力のすべてで圧倒しています。鐘楼＋王立厩舎の初動確保から、祭壇・教化の間を含む多面押し切りで完勝＆得失点差の最大化を狙えます。`;
      } else if (pcsDiff >= -20 && egcRatio >= 0.85) {
        vBox.className = 'verdict-banner even';
        vTitle.textContent = `🟡 戦力診断：接戦・陣形勝負（平均PCS ${pcsDiff >= 0 ? '+' : ''}${pcsDiff} / EGC ${(egcRatio * 100).toFixed(0)}%）`;
        vSub.textContent = `相手の混成上位帯と実効戦力が拮抗しています。主砲5名＋TG7/TG6精鋭を主力拠点へ集中させ、Slot 1英雄の異種乗算と鐘楼・厩舎バフの差で押し切る展開が鍵です。`;
      } else {
        vBox.className = 'verdict-banner danger';
        vTitle.textContent = `🔴 戦力診断：上位クジラ警戒・回避＆輜重ハイスト推奨（平均PCS ${pcsDiff} / EGC ${(egcRatio * 100).toFixed(0)}%）`;
        vSub.textContent = `PHX軍団1主力（TG8/PCS 770〜957）が混入する最悪想定です。クジラ駐屯拠点での正面消耗戦を絶対回避し、外周多点取り＋終盤50%エスクロー輜重ハイストで逆転・得失点差防衛を狙います。`;
      }

      const egcTg6Self = roundHalfEven1(stats.total_egc_m * (64 / (TG_REF * TG_REF)));
      const egcTg6Opp = roundHalfEven1(opp.total_egc_m * (64 / (TG_REF * TG_REF)));

      document.getElementById('kpiGrid').innerHTML = `
        <div class="kpi">
          <div class="k-lbl">参戦枠 / 控え枠<span class="k-lbl-sub">基準世代: TG${TG_REF}主力（#${SELF_KID}帯）</span></div>
          <div class="k-val" style="color:#7dd3fc">${stats.count} / 30 <span style="font-size:0.85rem;color:#fde68a">(控 ${getCounts().reserve}/20)</span></div>
          <div class="k-sub">計測済 ${stats.scored}名｜世代差大兵(FAT) ${stats.fat_warn}名</div>
        </div>
        <div class="kpi">
          <div class="k-lbl">全体平均 PCS<span class="k-lbl-sub">1兵あたりの強さ（質）</span></div>
          <div class="k-val">${stats.avg_pcs} ${diffBadge(stats.avg_pcs, opp.avg_pcs)}</div>
          <div class="k-sub">相手: ${opp.avg_pcs}（${opp.short_label}）</div>
        </div>
        <div class="kpi">
          <div class="k-lbl">Top 4 エース平均 PCS<span class="k-lbl-sub">主砲・駐屯リーダーの火力</span></div>
          <div class="k-val" style="color:#6ee7b7">${stats.avg_pcs_top4} ${diffBadge(stats.avg_pcs_top4, opp.avg_pcs_top4)}</div>
          <div class="k-sub">相手: ${opp.avg_pcs_top4}｜#5-10: ${stats.avg_pcs_5_10} vs ${opp.avg_pcs_5_10}</div>
        </div>
        <div class="kpi">
          <div class="k-lbl">推定兵力合計 (Troop_M)<span class="k-lbl-sub">動員できる兵量｜DTV＝連戦スタミナ</span></div>
          <div class="k-val">${stats.total_troop_m.toLocaleString()}M ${diffBadge(stats.total_troop_m, opp.total_troop_m, 'M')}</div>
          <div class="k-sub">相手: ${opp.total_troop_m.toLocaleString()}M｜平均DTV ${stats.avg_dtv} vs ${opp.avg_dtv}</div>
        </div>
        <div class="kpi" title="Python正本互換のEGC数値。TG${TG_REF}=1.00基準換算: 自軍 ${egcTg6Self.toLocaleString()}M vs 相手 ${egcTg6Opp.toLocaleString()}M（TG7=1.36倍 / TG6=1.00倍 / TG5=0.69倍 / TG4=0.44倍）">
          <div class="k-lbl">世代補正 実効耐久 (EGC)<span class="k-lbl-sub">TG${TG_REF}=1.00換算: ${egcTg6Self.toLocaleString()}M vs ${egcTg6Opp.toLocaleString()}M</span></div>
          <div class="k-val" style="color:#fcd34d">${stats.total_egc_m.toLocaleString()}M ${diffBadge(stats.total_egc_m, opp.total_egc_m, 'M')}</div>
          <div class="k-sub">相手: ${opp.total_egc_m.toLocaleString()}M｜#11+ PCS ${stats.avg_pcs_11_plus} vs ${opp.avg_pcs_11_plus}</div>
        </div>
      `;
    }

    function updateCharts(stats, opp) {
      if (!pcsChart || !troopChart) return;
      pcsChart.data.datasets[0].label = `#1354 [MPT] 選択中 (${stats.count}名)`;
      pcsChart.data.datasets[0].data = [stats.avg_pcs, stats.avg_pcs_top4, stats.avg_pcs_5_10, stats.avg_pcs_11_plus];
      pcsChart.data.datasets[1].label = opp.short_label;
      pcsChart.data.datasets[1].data = [opp.avg_pcs, opp.avg_pcs_top4, opp.avg_pcs_5_10, opp.avg_pcs_11_plus];
      pcsChart.update();

      troopChart.data.datasets[0].label = `#1354 [MPT] 選択中 (${stats.count}名)`;
      troopChart.data.datasets[0].data = [stats.total_troop_m, stats.total_egc_m];
      troopChart.data.datasets[1].label = opp.short_label;
      troopChart.data.datasets[1].data = [opp.total_troop_m, opp.total_egc_m];
      troopChart.update();
    }

    function renderSimulatorDashboard(stats, bandMembers) {
      const c = getCounts();
      document.getElementById('meterActive').textContent = `⚔️ 参戦: ${c.active} / ${MAX_ACTIVE}`;
      document.getElementById('meterReserve').textContent = `🔄 控え: ${c.reserve} / ${MAX_RESERVE}`;
      document.getElementById('meterOut').textContent = `⏸ 不参加: ${c.out}`;

      document.getElementById('btnFilterAll').textContent = `全員 (${MPT_ALL.length})`;
      document.getElementById('btnFilterActive').textContent = `参戦のみ (${c.active})`;
      document.getElementById('btnFilterReserve').textContent = `控えのみ (${c.reserve})`;
      document.getElementById('btnFilterOut').textContent = `不参加のみ (${c.out})`;

      document.getElementById('bandSummaryChips').innerHTML = `
        <span class="badge b-band1">班① 主砲 (${bandMembers.band1.length})</span>
        <span class="badge b-band2">班② TG7/6精鋭 (${bandMembers.band2.length})</span>
        <span class="badge b-band3">班③ TG6中堅 (${bandMembers.band3.length})</span>
        <span class="badge b-band4">班④ TG5主力 (${bandMembers.band4.length})</span>
        <span class="badge b-band5">班⑤ 遊撃回収 (${bandMembers.band5.length})</span>
      `;
      document.getElementById('aceChips').innerHTML = bandMembers.band1.length
        ? bandMembers.band1.map(m => `<span class="badge b-band1">${esc(m.name)} (${m.pcs ?? '-'}/TG${m.tg})</span>`).join('')
        : '<span style="color:#9ca3af">参戦者を選択してください</span>';

      document.getElementById('tgQuadSummary').innerHTML = `
        <span class="badge b-band1">TG7+: ${stats.tgDist.tg7}</span>
        <span class="badge b-band2">TG6: ${stats.tgDist.tg6}</span>
        <span class="badge b-band4">TG5: ${stats.tgDist.tg5}</span>
        <span class="badge b-muted">TG4以下: ${stats.tgDist.tg4m}</span>
        <span class="badge b-band3">A:${stats.quads.A} B:${stats.quads.B} C:${stats.quads.C} D:${stats.quads.D}</span>
        <span class="badge b-band5">⚠FAT: ${stats.fat_warn}名</span>
      `;
    }

    function renderRosterTable(bandMap) {
      const q = (document.getElementById('rosterSearch').value || '').trim().toLowerCase();
      let rows = MPT_ALL.filter(m => {
        const st = statusMap[m.uid];
        if (currentStatusFilter !== 'all' && st !== currentStatusFilter) return false;
        if (currentBandFilter !== 'all') {
          if (st !== 'active') return false;
          const binfo = bandMap[m.uid];
          if (!binfo || binfo.bid !== currentBandFilter) return false;
        }
        if (q) {
          const bLabel = (st === 'active' && bandMap[m.uid]) ? BAND_META[bandMap[m.uid].bid].label : '';
          return m.name.toLowerCase().includes(q) || bLabel.toLowerCase().includes(q) || (`tg${m.tg}`).includes(q);
        }
        return true;
      });

      const statusOrder = { active: 0, reserve: 1, out: 2 };
      rows.sort((a, b) => {
        if (currentStatusFilter === 'all') {
          const sd = statusOrder[statusMap[a.uid]] - statusOrder[statusMap[b.uid]];
          if (sd !== 0) return sd;
        }
        if (currentSort === 'tg') return (b.tg - a.tg) || ((b.pcs ?? -1) - (a.pcs ?? -1));
        if (currentSort === 'dtv') return ((b.dtv ?? -1) - (a.dtv ?? -1)) || ((b.troop_M ?? -1) - (a.troop_M ?? -1));
        if (currentSort === 'troop') return ((b.troop_M ?? -1) - (a.troop_M ?? -1)) || ((b.pcs ?? -1) - (a.pcs ?? -1));
        if (currentSort === 'join') return ((b.pcs_joiner ?? -1) - (a.pcs_joiner ?? -1)) || ((b.pcs ?? -1) - (a.pcs ?? -1));
        return ((b.pcs !== null) - (a.pcs !== null)) || ((b.pcs ?? -1) - (a.pcs ?? -1)) || ((b.dtv ?? -1) - (a.dtv ?? -1)) || (b.power_M - a.power_M);
      });

      const tbody = document.getElementById('rosterBody');
      if (!rows.length) {
        tbody.innerHTML = '<tr><td colspan="10" style="text-align:center;color:#9ca3af;padding:24px">条件に一致するメンバーがいません</td></tr>';
        return;
      }

      tbody.innerHTML = rows.map(m => {
        const st = statusMap[m.uid];
        const binfo = st === 'active' ? bandMap[m.uid] : null;
        const bandBadge = binfo
          ? `<span class="badge b-${binfo.bid}">${BAND_META[binfo.bid].label}</span>`
          : (st === 'reserve'
            ? '<span class="badge b-band4">🔄 控え待機</span>'
            : '<span class="badge b-muted">⏸ 不参加</span>');
        const missionText = binfo
          ? BAND_META[binfo.bid].mission
          : (st === 'reserve' ? '欠員発生時の繰上げ候補（開戦15分前に待機）' : '今回は不参加枠');
        const fatTag = computeEraFatWarn(m, TG_REF) ? ' <span class="badge b-band5" title="TG6主力基準に対して低世代かつ大兵のため主力駐屯混入注意">⚠世代差大兵</span>' : '';
        const flagTag = m.flag !== 'A' ? ` <span class="badge b-muted">Flag ${m.flag}</span>` : '';
        const rankCell = binfo ? `<strong>#${binfo.activeRank}</strong>` : '<span style="color:#64748b">-</span>';
        const pcsTxt = m.pcs !== null ? `<strong>${m.pcs}</strong>` : '<span style="color:#64748b">未計測</span>';
        const joinTxt = m.pcs_joiner !== null ? m.pcs_joiner : '-';
        const dtvTxt = m.dtv !== null ? m.dtv.toFixed(1) : '-';
        const troopTxt = m.troop_M !== null ? `${m.troop_M.toFixed(1)}M` : `${m.power_M.toFixed(1)}M(総)`;

        return `<tr class="row-${st}">
          <td>${rankCell}</td>
          <td>
            <div class="state-seg" role="group" aria-label="${esc(m.name)} の参加状態">
              <button type="button" class="seg-btn ${st === 'active' ? 'is-active' : ''}" data-uid="${m.uid}" data-st="active">参戦</button>
              <button type="button" class="seg-btn ${st === 'reserve' ? 'is-reserve' : ''}" data-uid="${m.uid}" data-st="reserve">控え</button>
              <button type="button" class="seg-btn ${st === 'out' ? 'is-out' : ''}" data-uid="${m.uid}" data-st="out">不参加</button>
            </div>
          </td>
          <td><strong>${esc(m.name)}</strong>${fatTag}${flagTag}</td>
          <td>${bandBadge}</td>
          <td>Stv ${m.stove_lv} <strong>(TG${m.tg})</strong></td>
          <td>${pcsTxt}</td>
          <td>${joinTxt}</td>
          <td>${dtvTxt}</td>
          <td>${troopTxt}</td>
          <td style="font-size:0.78rem;color:#d1d5db">${esc(missionText)}</td>
        </tr>`;
      }).join('');
    }

    function recalcAndRenderAll() {
      const activeMembers = MPT_ALL.filter(m => statusMap[m.uid] === 'active');
      const { bandMap, bandMembers } = assignBands(activeMembers);
      const stats = computeSelfStats(activeMembers);
      const opp = OPP_PRESETS[currentOppKey];

      renderKpisAndVerdict(stats, opp);
      updateCharts(stats, opp);
      renderSimulatorDashboard(stats, bandMembers);
      renderRosterTable(bandMap);
    }

    function renderEnemyTables() {
      document.getElementById('oppL2Body').innerHTML = OPP_L2_TOP10.map((m, i) => `
        <tr>
          <td><strong>${i + 1}</strong></td>
          <td><strong>${esc(m.name)}</strong>${computeEraFatWarn(m, TG_REF) ? ' <span class="badge b-band5">⚠世代差大兵</span>' : ''}</td>
          <td>Stv ${m.stove_lv} (TG${m.tg})</td>
          <td><strong>${m.pcs}</strong></td>
          <td>${m.dtv.toFixed(1)}</td>
          <td>${m.troop_M.toFixed(1)}M</td>
        </tr>
      `).join('');

      document.getElementById('oppAlertBody').innerHTML = OPP_ALERT_TOP5.map((m, i) => `
        <tr>
          <td><strong>${i + 1}</strong></td>
          <td><strong>${esc(m.name)}</strong> ${m.tg >= 8 ? '<span class="badge b-band5">TG8危険</span>' : ''}${computeEraFatWarn(m, TG_REF) ? ' <span class="badge b-band5">⚠世代差大兵</span>' : ''}</td>
          <td>Stv ${m.stove_lv} (TG${m.tg})</td>
          <td><strong style="color:#fca5a5">${m.pcs}</strong></td>
          <td>${m.dtv.toFixed(1)}</td>
          <td>${m.troop_M.toFixed(1)}M</td>
        </tr>
      `).join('');
    }

    const _measureCtx = document.createElement('canvas').getContext('2d');
    function measureSvgBoxWidth(text) {
      if (_measureCtx) {
        _measureCtx.font = "800 12px 'Noto Sans JP', sans-serif";
        return Math.max(132, Math.ceil(_measureCtx.measureText(text).width) + 28);
      }
      return Math.max(136, text.length * 12 + 24);
    }

    function renderPhase(key) {
      currentPhase = key;
      const arrows = PHASE_ARROWS[key];
      const svg = document.getElementById('mapSvg');
      let inner = `<defs>
        <marker id="arr-blue" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#38bdf8"/></marker>
        <marker id="arr-amber" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#f59e0b"/></marker>
        <marker id="arr-purple" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#a855f7"/></marker>
        <marker id="arr-green" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#10b981"/></marker>
        <marker id="arr-red" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M 0 1 L 10 5 L 0 9 z" fill="#ef4444"/></marker>
      </defs>`;
      const markMap = {'#38bdf8':'arr-blue','#f59e0b':'arr-amber','#a855f7':'arr-purple','#10b981':'arr-green','#ef4444':'arr-red'};
      arrows.forEach(a => {
        const boxW = measureSvgBoxWidth(a.label);
        let mx = a.lx !== undefined ? a.lx : (a.x1 + a.x2) / 2;
        mx = Math.max(boxW / 2 + 8, Math.min(1000 - boxW / 2 - 8, mx));
        const my = a.ly !== undefined ? a.ly : (a.y1 + a.y2) / 2 - 18;
        inner += `<line x1="${a.x1}" y1="${a.y1}" x2="${a.x2}" y2="${a.y2}" stroke="${a.color}" stroke-width="4" stroke-dasharray="10,6" marker-end="url(#${markMap[a.color]})" />`;
        inner += `<rect x="${mx - boxW / 2}" y="${my - 12}" width="${boxW}" height="24" rx="6" fill="rgba(9,13,22,0.92)" stroke="${a.color}" stroke-width="1.2"/>`;
        inner += `<text x="${mx}" y="${my + 4}" fill="#f8fafc" font-size="11.5" font-weight="800" text-anchor="middle">${esc(a.label)}</text>`;
      });
      svg.innerHTML = inner;
      document.getElementById('phaseDetailBox').innerHTML = PHASE_DESCS[key];
    }

    function initCharts() {
      pcsChart = new Chart(document.getElementById('pcsChart'), {
        type: 'bar',
        data: {
          labels: ['全体平均', 'Top 4 (主砲)', '#5〜10 (精鋭)', '#11以降 (中堅)'],
          datasets: [
            { label: '#1354 [MPT]', data: [0, 0, 0, 0], backgroundColor: 'rgba(56, 189, 248, 0.80)', borderRadius: 6 },
            { label: '#1416 [PHX]', data: [0, 0, 0, 0], backgroundColor: 'rgba(168, 85, 247, 0.78)', borderRadius: 6 }
          ]
        },
        options: {
          plugins: { legend: { labels: { color: '#e5e7eb' } } },
          scales: {
            x: { ticks: { color: '#cbd5e1' }, grid: { color: 'rgba(255,255,255,0.06)' } },
            y: { min: 0, max: 1000, ticks: { color: '#cbd5e1' }, grid: { color: 'rgba(255,255,255,0.08)' } }
          }
        }
      });

      troopChart = new Chart(document.getElementById('troopChart'), {
        type: 'bar',
        data: {
          labels: ['推定総兵力 (Troop_M)', '世代補正 実効耐久 (EGC)'],
          datasets: [
            { label: '#1354 [MPT]', data: [0, 0], backgroundColor: 'rgba(56, 189, 248, 0.80)', borderRadius: 6 },
            { label: '#1416 [PHX]', data: [0, 0], backgroundColor: 'rgba(168, 85, 247, 0.78)', borderRadius: 6 }
          ]
        },
        options: {
          plugins: { legend: { labels: { color: '#e5e7eb' } } },
          scales: {
            x: { ticks: { color: '#cbd5e1' }, grid: { color: 'rgba(255,255,255,0.06)' } },
            y: { min: 0, ticks: { color: '#cbd5e1' }, grid: { color: 'rgba(255,255,255,0.08)' } }
          }
        }
      });
    }

    // Event wiring
    document.getElementById('rosterBody').addEventListener('click', e => {
      const btn = e.target.closest('.seg-btn');
      if (!btn) return;
      setMemberStatus(Number(btn.dataset.uid), btn.dataset.st);
    });

    document.querySelectorAll('[data-opp-preset]').forEach(btn => {
      btn.addEventListener('click', () => {
        currentOppKey = btn.dataset.oppPreset;
        document.querySelectorAll('[data-opp-preset]').forEach(b => b.classList.toggle('active', b.dataset.oppPreset === currentOppKey));
        saveState();
        recalcAndRenderAll();
      });
    });

    document.querySelectorAll('[data-status-filter]').forEach(btn => {
      btn.addEventListener('click', () => {
        currentStatusFilter = btn.dataset.statusFilter;
        document.querySelectorAll('[data-status-filter]').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        recalcAndRenderAll();
      });
    });

    document.querySelectorAll('[data-band-filter]').forEach(btn => {
      btn.addEventListener('click', () => {
        currentBandFilter = btn.dataset.bandFilter;
        document.querySelectorAll('[data-band-filter]').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        recalcAndRenderAll();
      });
    });

    document.getElementById('rosterSearch').addEventListener('input', recalcAndRenderAll);
    document.getElementById('rosterSort').addEventListener('change', e => {
      currentSort = e.target.value;
      recalcAndRenderAll();
    });

    document.getElementById('presetPcsBtn').addEventListener('click', () => applyPreset('pcs'));
    document.getElementById('presetTgBtn').addEventListener('click', () => applyPreset('tg'));
    document.getElementById('presetDtvBtn').addEventListener('click', () => applyPreset('dtv'));
    document.getElementById('resetRosterBtn').addEventListener('click', resetRoster);
    document.getElementById('shareUrlBtn').addEventListener('click', copyShareUrl);

    document.querySelectorAll('[data-phase]').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('[data-phase]').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        renderPhase(btn.dataset.phase);
      });
    });

    // Boot
    initCharts();
    loadInitialState();
    document.querySelectorAll('[data-opp-preset]').forEach(b => b.classList.toggle('active', b.dataset.oppPreset === currentOppKey));
    renderEnemyTables();
    renderPhase('p1');
    recalcAndRenderAll();
    """

    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="robots" content="noindex, nofollow, noarchive">
  <link rel="icon" href="data:,">
  <title>#1354 [MPT] vs #1416 [PHX] 軍団2｜聖剣頂上リーグ 作戦＆30枠編成シミュレーター</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@700;900&family=Noto+Sans+JP:wght@400;500;700;900&display=swap" rel="stylesheet">
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <style>{PORTAL_CSS}</style>
</head>
<body>
  <nav class="top-nav">
    <div class="top-nav-inner">
      <div class="brand-tag">⚔️ #1354 [MPT] 聖剣リーグ作戦ポータル</div>
      <div class="nav-links">
        <a href="#summary">01 戦力診断</a>
        <a href="#roster">02 30枠シミュレーター</a>
        <a href="#glossary">03 用語・計算式</a>
        <a href="#basic-ui">04 基礎UI・英雄</a>
        <a href="#tactical-map">05 戦術マップ</a>
        <a href="#timeline">06 タイムライン</a>
        <a href="#enemy-risk">07 相手PHX分析</a>
      </div>
    </div>
  </nav>

  <main class="container">
    <header class="hero">
      <img class="hero-bg" src="assets/generated/banner_swordland_showdown.jpg" alt="聖剣頂上リーグ MPT vs PHX バナー">
      <div class="hero-overlay">
        <span class="pill">⚔️ 聖剣頂上リーグ｜30枠インタラクティブ編成シミュレーター搭載</span>
        <h1>#1354 [MPT] 軍団1 vs #1416 [PHX] 軍団2<br>リアルタイム戦力診断＆作戦ポータル</h1>
        <p class="hero-sub">マッスルパーティー（MPT）全75名から「参戦30枠・控え20枠」を自由に差し替えて、平均PCS（1兵の強さ）・世代補正 実効耐久（EGC）・班①〜⑤自動配属・グラフ比較をその場で再計算できる実践ポータルです。</p>
        <div class="match-strip">
          <div class="match-box self">
            <div class="lbl">自軍（軍団1・全75名から30枠調整可）</div>
            <div class="val" style="color:#7dd3fc">#1354 [MPT] マッスルパーティー</div>
            <div class="lbl" id="heroSelfSub">参戦 30/30名｜平均PCS 448.8｜EGC 2,597.5M</div>
          </div>
          <div class="match-box opp">
            <div class="lbl">対戦相手（下のボタンで3パターン切替）</div>
            <div class="val" style="color:#e9d5ff" id="heroOppVal">PHX 軍団2 (#31-60)</div>
            <div class="lbl" id="heroOppSub">PCS 394.0 / Top4 465.8 / EGC 1,890.4M</div>
          </div>
          <div class="match-box">
            <div class="lbl">基本勝ち筋（基準世代 TG{tg_ref} 主力時代）</div>
            <div class="val" style="color:#fcd34d">正面押し切り ＋ 輜重ハイスト</div>
            <div class="lbl">標準軍団2は全指標圧倒／クジラ混入時のみ回避</div>
          </div>
        </div>
      </div>
    </header>

    <!-- ONBOARDING 3-STEP CARD -->
    <div class="onboard-card" id="onboarding">
      <div class="onboard-head">
        <h2>📘 はじめての方へ：30秒でわかる使い方（3ステップ）</h2>
        <span class="badge b-band2">サーバー世代適応済：#1354帯（TG{tg_ref} 主力基準）</span>
      </div>
      <div class="step-grid">
        <div class="step-box">
          <div>
            <span class="step-badge">Step 1｜全メンバー</span>
            <p>検索欄で<strong>自分の名前を検索</strong>して、自動割り当てされた<strong>「担当班（班①〜⑤）」</strong>と聖剣での動き方を確認しましょう。</p>
          </div>
          <a class="step-jump" href="#roster">🔍 自分の名前を検索する ↓</a>
        </div>
        <div class="step-box">
          <div>
            <span class="step-badge">Step 2｜R4/R5・作戦担当</span>
            <p>下の「30枠シミュレーター」で当日の出席者を <strong>参戦 / 控え / 不参加</strong> でポチポチ切替。戦力・班分け・グラフが<strong>自動で即時更新</strong>されます！</p>
          </div>
          <a class="step-jump" href="#roster">⚙️ 30枠を調整する ↓</a>
        </div>
        <div class="step-box">
          <div>
            <span class="step-badge">Step 3｜同盟チャット共有</span>
            <p>確定したら<strong>「🔗 共有URLをコピー」</strong>を押して同盟チャット・Discordへ貼るだけ！決まった30名＋控え編成を全員へそのまま共有できます。</p>
          </div>
          <a class="step-jump" href="#summary">📊 戦力診断＆相手切替を見る ↓</a>
        </div>
      </div>
    </div>

    <!-- SECTION 01 -->
    <section id="summary">
      <div class="sec-head">
        <span class="sec-num">01</span>
        <h2>30秒でわかる戦力診断 ＆ 相手想定プリセット切替</h2>
      </div>

      <div class="opp-preset-bar">
        <div>
          <strong style="color:#e9d5ff;font-size:0.88rem">🎯 相手 #1416 [PHX] 想定ライン切替</strong>
          <div id="oppPresetDesc" style="font-size:0.78rem;color:#cbd5e1;margin-top:2px"></div>
        </div>
        <div class="opp-preset-btns">
          <button type="button" class="preset-opp-btn active" data-opp-preset="std">① 標準 軍団2 (#31〜#60)</button>
          <button type="button" class="preset-opp-btn" data-opp-preset="mid">② 中堅・混成警戒 (#16〜#45)</button>
          <button type="button" class="preset-opp-btn" data-opp-preset="alert">③ 軍団1フル主力警戒 (#1〜#30)</button>
        </div>
      </div>

      <div id="verdictBanner" class="verdict-banner win">
        <div>
          <div id="verdictTitle" class="verdict-title">戦力診断を計算中...</div>
          <div id="verdictSub" class="verdict-sub"></div>
        </div>
      </div>

      <div id="kpiGrid" class="kpi-grid"></div>

      <div class="grid-2" style="margin-bottom:16px">
        <div class="callout ok">
          <h3>✅ 勝ち筋（標準 軍団2想定に対する必勝プラン）</h3>
          <ul>
            <li><strong>全指標で大幅優位：</strong>初期Top30比較で 平均PCS <code>448.8 vs 394.0 (+54.8)</code>、Top4 <code>590.2 vs 465.8 (+124.4)</code>、世代補正 実効耐久(EGC) <code>2,597.5M vs 1,890.4M (+707.1M / 約1.37倍)</code>。</li>
            <li><strong>初動〜中盤は正面押し切り＆多面展開：</strong>班①（<code>あーりー</code> / <code>ゴリ子</code> / <code>よつば社長</code> / <code>Lets 砲台</code> / <code>オレンジ</code>）＋班②（TG7/TG6精鋭）が <strong>鐘楼・王立厩舎 → 教化の間・聖剣祭壇</strong> を主導し、班③④が東西聖域・修道院を同時制圧。</li>
            <li><strong>得失点差まで稼ぎ切る：</strong>聖剣リーグは昇格順位に得失点差が効くため、残り20分〜0秒も50%輜重ハイストと地下貯蔵庫回収を止めない。</li>
          </ul>
        </div>
        <div class="callout ng">
          <h3>⚠️ 要警戒リスク（PHX軍団1の上位クジラ混入時）</h3>
          <ul>
            <li><strong>最悪想定（#1〜#30混入）：</strong>PHX全体首位には <code>Count Chocula (PCS 957 / TG8 / 461M)</code>・<code>Lady Deathflakes (PCS 774 / TG8)</code>・<code>E£y5ium (PCS 668 / TG7)</code> らの超上位層が存在。</li>
            <li><strong>クジラ拠点は絶対スルー：</strong>もし軍団2にTG8クジラが紛れ込んでいたら、その1拠点への正面突撃は厳禁。残りの空き聖域・修道院・鐘楼・厩舎を班①〜④で圧倒し、ポイント総量で突き放す。</li>
            <li><strong>TG6・TG7主力純化とSlot 1地雷の防止：</strong>#1354帯は <strong>TG6・TG7が主力の中核</strong>（TG7=1.36倍 / TG6=1.00倍 / TG5=0.69倍 / TG4=0.44倍）。主力駐屯（定員15枠）は班①②を優先し、TG4以下の大兵混入と合流Slot 1地雷を防ぎます。</li>
          </ul>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <h3 style="font-size:0.95rem;margin-bottom:10px;color:var(--gold-lt)">📊 戦闘質 PCS 帯域比較（30枠変更で即時更新）</h3>
          <canvas id="pcsChart" height="205"></canvas>
        </div>
        <div class="card">
          <h3 style="font-size:0.95rem;margin-bottom:10px;color:var(--gold-lt)">🛡️ 推定兵力 ＆ 世代補正 実効耐久 (EGC) 比較</h3>
          <canvas id="troopChart" height="205"></canvas>
        </div>
      </div>
    </section>

    <!-- SECTION 02: INTERACTIVE 30-SLOT ROSTER SIMULATOR -->
    <section id="roster">
      <div class="sec-head">
        <span class="sec-num">02</span>
        <h2>30枠インタラクティブ編成シミュレーター ＆ 班①〜⑤自動配属</h2>
      </div>

      <div class="card">
        <div class="sim-guide-bar">
          <div class="legend-row">
            <strong style="color:var(--gold-lt)">🧭 操作ガイド：</strong>
            <span class="leg-dot leg-blue">● 青＝参戦（最大30名）</span>
            <span class="leg-dot leg-amber">● 黄＝控え（最大20名）</span>
            <span class="leg-dot leg-gray">● 灰＝不参加</span>
          </div>
          <div>
            💡 <strong>自動編成プリセット</strong>（<code>PCS順</code>＝火力重視 / <code>TG優先</code>＝世代重視 / <code>兵力優先</code>＝連戦スタミナ重視）と、上の<strong>相手「軍団2」想定タブ</strong>（標準#31-60 / 混成#16-45 / 軍団1警戒#1-30）を切り替えてシミュレーションできます。
          </div>
        </div>

        <div class="sim-dashboard">
          <div class="sim-counters">
            <div class="slot-meter">
              <span id="meterActive" class="meter-chip meter-active">⚔️ 参戦: 30 / 30</span>
              <span id="meterReserve" class="meter-chip meter-reserve">🔄 控え: 20 / 20</span>
              <span id="meterOut" class="meter-chip meter-out">⏸ 不参加: 25</span>
            </div>
            <div class="sim-preset-row">
              <button type="button" id="presetPcsBtn" class="action-btn primary">⭐ PCS上位30名</button>
              <button type="button" id="presetTgBtn" class="action-btn">🔥 TG優先30名</button>
              <button type="button" id="presetDtvBtn" class="action-btn">🛡️ 兵力(DTV)優先30名</button>
              <button type="button" id="resetRosterBtn" class="action-btn">↺ 編成をリセット</button>
              <button type="button" id="shareUrlBtn" class="action-btn share">🔗 共有URLをコピー</button>
            </div>
          </div>
          <div class="sim-stats-strip">
            <div class="mini-panel">
              <div class="mp-title">📋 班①〜⑤ 自動配属（参戦枠からリアルタイム分類）</div>
              <div id="bandSummaryChips" class="chip-wrap"></div>
            </div>
            <div class="mini-panel">
              <div class="mp-title">🔥 現在の班① 主砲エース（参戦者PCS上位5名）</div>
              <div id="aceChips" class="chip-wrap"></div>
            </div>
            <div class="mini-panel">
              <div class="mp-title">🧬 参戦枠 TG分布・4象限・世代差大兵(FAT)</div>
              <div id="tgQuadSummary" class="chip-wrap"></div>
            </div>
          </div>
        </div>

        <div class="filter-bar">
          <input id="rosterSearch" class="search-input" type="text" placeholder="🔍 プレイヤー名・班・TGで検索（例: あーりー, TG6）...">
          <select id="rosterSort" class="sort-select" aria-label="並び替え">
            <option value="pcs">並び替え: PCS順</option>
            <option value="tg">並び替え: TG(火炉)順</option>
            <option value="dtv">並び替え: 兵余裕 DTV順</option>
            <option value="troop">並び替え: 推定兵力順</option>
            <option value="join">並び替え: 合流 Join順</option>
          </select>
        </div>

        <div class="filter-bar">
          <button type="button" id="btnFilterAll" class="tab-btn active" data-status-filter="all">全員 (75)</button>
          <button type="button" id="btnFilterActive" class="tab-btn" data-status-filter="active">参戦のみ (30)</button>
          <button type="button" id="btnFilterReserve" class="tab-btn" data-status-filter="reserve">控えのみ (20)</button>
          <button type="button" id="btnFilterOut" class="tab-btn" data-status-filter="out">不参加のみ (25)</button>
          <span style="color:rgba(255,255,255,0.2)">|</span>
          <button type="button" class="tab-btn active" data-band-filter="all">全班</button>
          <button type="button" class="tab-btn" data-band-filter="band1">班①主砲</button>
          <button type="button" class="tab-btn" data-band-filter="band2">班②精鋭</button>
          <button type="button" class="tab-btn" data-band-filter="band3">班③TG6中堅</button>
          <button type="button" class="tab-btn" data-band-filter="band4">班④TG5主力</button>
          <button type="button" class="tab-btn" data-band-filter="band5">班⑤回収</button>
        </div>

        <p style="font-size:0.78rem;color:var(--muted);margin-bottom:10px">
          ※各行の <strong>[参戦 / 控え / 不参加]</strong> をクリックすると自動保存（<code>localStorage</code>）され、上のKPI・グラフ・班配属が即座に再計算されます。各指標の意味は <a href="#glossary" style="color:#7dd3fc"><strong>03 用語・計算式ガイド</strong></a> を参照してください。
        </p>

        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>順</th>
                <th>出撃枠切替</th>
                <th>プレイヤー名</th>
                <th>自動担当班</th>
                <th><a class="th-help" href="#g-tg">TG(火炉)<span class="q-dot">?</span></a><span class="th-sub">兵の世代</span></th>
                <th><a class="th-help" href="#g-pcs">PCS<span class="q-dot">?</span></a><span class="th-sub">1兵の強さ</span></th>
                <th><a class="th-help" href="#g-join">Join<span class="q-dot">?</span></a><span class="th-sub">合流貢献度</span></th>
                <th><a class="th-help" href="#g-dtv">DTV<span class="q-dot">?</span></a><span class="th-sub">連戦スタミナ</span></th>
                <th><a class="th-help" href="#g-troop">推定兵力<span class="q-dot">?</span></a><span class="th-sub">動く兵量</span></th>
                <th>聖剣内ミッション</th>
              </tr>
            </thead>
            <tbody id="rosterBody"></tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- SECTION 03: GLOSSARY -->
    <section id="glossary">
      <div class="sec-head">
        <span class="sec-num">03</span>
        <h2>初心者向け「専門用語・計算式ガイド」</h2>
      </div>
      <div class="card" style="margin-bottom:16px">
        <p style="font-size:0.88rem;color:#e5e7eb">
          ゲーム内の「総戦力（Power）」は <strong>兵士を大量に抱えるだけで簡単に水増しできる</strong> ため、総戦力だけで主砲や駐屯を決めると「見た目ほど強くない部隊」が主力拠点を溶かしてしまいます。本ポータルでは <strong>MightPulse（秘境試練6塔 ＋ 移民スコア ＋ 火炉Lv）</strong> を使い、<strong>「1兵あたりの強さ（質）」と「動員できる兵隊量（余裕度）」</strong> を5指標に分解して評価しています。
        </p>
      </div>
      <div class="glossary-grid">
        <article id="g-tg" class="term-card">
          <div class="t-head"><span class="t-title">① TG(火炉) — 真金世代ティア</span><span class="t-range">#1354基準: TG{tg_ref}主力</span></div>
          <div class="t-easy"><strong>一言イメージ：兵隊の世代ランク（基礎ステータスの土台）。</strong><br>#1354帯では <strong>TG6が主力基準、TG7が最上位</strong> です。TG6＝1.00倍とした相対耐久比は <strong>TG7＝1.36倍 / TG6＝1.00倍 / TG5＝0.69倍 / TG4＝0.44倍</strong> となります。</div>
          <div class="t-formula">TG = clip(floor((火炉Lv - 30) / 5), 1, 8)<br>・Lv.55〜59＝TG5 (0.69倍) ｜ Lv.60〜64＝TG6 (1.00倍・主力基準) ｜ Lv.65〜69＝TG7 (1.36倍)<br>・世代補正 実効耐久 EGC_M ＝ 推定兵力 × (TG / 8)² （他鯖比較互換・TG6基準比は×1.78）</div>
          <div class="t-use"><strong>🎯 MPTでの活かし方：</strong>MPT初期30名は <strong>TG7: 1名（ゴリ子）＋ TG6: 15名 ＋ TG5: 13名 ＋ TG4: 1名</strong>。<strong>TG6・TG7が主力の中核</strong>なので班①②として主力拠点（定員15枠）へ集中させ、<strong>TG4以下の大兵のみ</strong>駐屯混入に注意して別レーンへ分離します。</div>
        </article>

        <article id="g-pcs" class="term-card">
          <div class="t-head"><span class="t-title">② 戦闘質 PCS — 純粋戦闘スコア</span><span class="t-range">0 〜 1,000 点</span></div>
          <div class="t-easy"><strong>一言イメージ：「兵数を抜いた1兵あたりの純粋な強さ（砲台向き度）」。</strong><br>護符・領主装備・英雄・研究・ペットから算出。兵数に左右されず、<strong>高い人ほど集結・駐屯リーダーに最適</strong>です。</div>
          <div class="t-formula">1) 秘境試練6塔を各上限 CAP で0〜1に正規化<br>CAP = &#123;CC:400, MF:440, KN:320, FoL:340, Col:800, RS:840&#125;<br>2) Q_core = 0.26×CC + 0.20×Col + 0.18×MF + 0.14×KN + 0.14×RS + 0.08×FoL<br>3) TC = min(Stove, 70), wps = Mig / TC + 2226<br>PCS = 1000 × clip(0.88 × Q_core + 0.12 × clip(wps / 42000, 0, 1), 0, 1)</div>
          <div class="t-use"><strong>🎯 MPTでの活かし方：</strong><code>あーりー (PCS 721)</code>・<code>ゴリ子 (590)</code>・<code>よつば社長 (533)</code>・<code>Lets 砲台 (517)</code>・<code>オレンジ (515)</code> の上位5名が主砲核。PHX軍団2標準（Top4平均 465.8）に対して+124点の圧倒的火力差があります。</div>
        </article>

        <article id="g-join" class="term-card">
          <div class="t-head"><span class="t-title">③ 合流 Join — 乗る時専用スコア</span><span class="t-range">0 〜 1,000 点</span></div>
          <div class="t-easy"><strong>一言イメージ：「自分が砲台の集結・駐屯へ合流（乗る）ときの貢献度」。</strong><br>合流側（ジョイナー）では自分の研究や領主装備は使われず、<strong>「一番左（Slot 1）の英雄スキル」と「送る兵のTG」</strong> が効きます。</div>
          <div class="t-formula">PCS_joiner = 1000 × (0.45×n_Col[英雄] + 0.15×n_RS[総合] + 0.10×n_CC + 0.05×n_MF + 0.25×(TG / 8))</div>
          <div class="t-use"><strong>🎯 MPTでの活かし方：</strong><code>ゴリ子 (Join 671 / TG7)</code>・<code>よつば社長 (589)</code>・<code>オレンジ (569)</code>・<code>Lets 砲台 (567)</code>・<code>Aiai (559)</code>・<code>roi (555)</code> が主砲へ相互合流することで最高火力を引き出せます。</div>
        </article>

        <article id="g-troop" class="term-card">
          <div class="t-head"><span class="t-title">④ 推定兵力（Troop_M）</span><span class="t-range">単位：M（百万戦力）</span></div>
          <div class="t-easy"><strong>一言イメージ：「総戦力から建物・研究などの固定戦力を引いた、いま動く兵隊量」。</strong><br>直近の戦闘で兵を消耗している場合、総戦力が高く見えても推定兵力が小さく出ます。</div>
          <div class="t-formula">BasePower_M = 5.79 × (wps ^ 0.318)<br>TroopPower_M = max(総戦力M - BasePower_M, 0)<br>兵比率 phi = TroopPower_M / 総戦力M</div>
          <div class="t-use"><strong>🎯 MPTでの活かし方：</strong>初期30名の推定総兵力は <strong>5,115.7M</strong>（対PHX軍団2標準 4,036.7M＝<strong>+1,079M優位</strong>）。欠席者を差し替える際もシミュレーターで総兵力の変動を確認できます。</div>
        </article>

        <article id="g-dtv" class="term-card">
          <div class="t-head"><span class="t-title">⑤ 兵余裕 DTV — 出撃スタミナ余裕度</span><span class="t-range">0 〜 100 点（目安60+）</span></div>
          <div class="t-easy"><strong>一言イメージ：「聖剣1時間を通して前線に兵を出し続けられるスタミナ余裕」。</strong><br>TG世代係数・推定兵量・兵比率を組み合わせて「連戦耐久力」を0〜100点で示します。</div>
          <div class="t-formula">a = clip(ln(1 + TroopPower_M / 20) / ln(31), 0, 1)<br>s = clip((phi - 0.15) / 0.65, 0.02, 1.0)<br>qf = max(1 - 0.04 × (8 - TG), 0.60)<br>DTV = 100 × qf × (a ^ 0.6) × (s ^ 0.4)</div>
          <div class="t-use"><strong>🎯 MPTでの活かし方：</strong>DTV 60以上のメンバー（初期15名）が前線の回転を支えます。なお本ポータルの <code>⚠世代差大兵 (FAT)</code> は #1354基準（TG{tg_ref}主力）に最適化済みで、<strong>TG6・TG7や主砲（PCS 600+）は警告対象外</strong>とし、TG4以下大兵（150M+）または低PCSのTG5大兵（200M+ かつ PCS&lt;450）のみを検知します。</div>
        </article>
      </div>

      <div class="card" style="margin-top:14px">
        <h3 style="font-size:0.96rem;color:var(--gold-lt);margin-bottom:4px">📖 初心者向け：聖剣リーグ 重要ルール・用語ミニ辞典</h3>
        <div class="dict-grid">
          <div class="dict-item"><strong>🗺️ 4象限（A / B / C / D）</strong><code>PCS≧600 &amp; DTV≧60</code> が <strong>A象限（主砲）</strong>、<code>DTV≧60</code> が <strong>B象限（精鋭合流）</strong>、<code>PCS≧600</code> 兵少が <strong>C象限</strong>、両方控えめが <strong>D象限（遊撃・回収）</strong> です。</div>
          <div class="dict-item"><strong>🧬 Slot 1（一番左英雄）＆ 異種乗算</strong>集結・駐屯に乗るスキルは参加者の <strong>一番左の英雄・第1遠征スキル（上位4名まで）</strong> だけ！「攻撃+25% × 殺傷+25% × 敵被ダメ増」を混ぜるほど倍率が伸びます。</div>
          <div class="dict-item"><strong>📦 保有50%輜重ドロップ（エスクロー）</strong>拠点を保持して貯まる同盟ポイントの <strong>50%は拠点上に保管</strong> されます。落城させると周囲に箱が散らばり、<strong>どちらの同盟でも拾えます</strong>。</div>
          <div class="dict-item"><strong>⏱️ 残り時間タイマー＆12分退場ルール</strong>戦場上部は <strong>60:00 → 00:00 のカウントダウン</strong>。経過15分＝残り45:00。<strong>残り22:00以降は12分退場禁止</strong>（再入場できなくなるため）。</div>
          <div class="dict-item"><strong>🏆 リーグ昇格と「得失点差」</strong>勝敗だけでなく <strong>自軍ポイント − 相手ポイント</strong> も順位に効きます。優勢でも劣勢でも残り0秒まで箱・地下貯蔵庫を拾い切りましょう。</div>
          <div class="dict-item"><strong>🔍 Flag A〜D（データ信頼度）</strong>A＝6塔＋移民スコア完備、B/C＝片方のみ（数学補完）、D＝両方未取得（算出対象外）。下の「07 相手PHX分析」に全件開示しています。</div>
        </div>
      </div>
    </section>

    <!-- SECTION 04: BASIC UI & HEROES -->
    <section id="basic-ui">
      <div class="sec-head">
        <span class="sec-num">04</span>
        <h2>基礎UI ＆ Slot 1（一番左）推奨英雄 vs 絶対禁止英雄</h2>
      </div>
      <div class="grid-3" style="margin-bottom:16px">
        <div class="ui-shot">
          <img src="assets/generated/infirmary_ready_scene.jpg" alt="医務室準備">
          <div class="cap"><span class="ui-tag tag-gen">戦術イメージ</span><strong>開戦15分前：医務室の負傷兵を必ず「0」に！</strong><br><img src="assets/ui/icon_infirmary.png" alt="医務室"> 医務室に負傷兵が1兵でも残っていると聖剣戦場へ入場できません。出撃中マーチもすべて帰還させておきます。</div>
        </div>
        <div class="ui-shot">
          <img src="assets/swordland/ui_entry_timezone_ja.png" alt="軍団エントリー">
          <div class="cap"><span class="ui-tag tag-real">実機UI</span><strong>参戦枠と担当班の事前確認</strong><br>エントリー確定後は開戦5分前までにオンライン集合。上のシミュレーターで確定した自分の担当班（班①〜⑤）と控え繰上げを確認します。</div>
        </div>
        <div class="ui-shot">
          <img src="assets/ui/ui_tg8_refinement_ja.png" alt="真金兵質">
          <div class="cap"><span class="ui-tag tag-real">実機UI</span><strong>#1354基準（TG6・TG7主力）の駐屯純化</strong><br><img src="assets/ui/icon_truegold_crucible.png" alt="るつぼ"> TG6＝1.00倍基準で <strong>TG7＝1.36倍・TG5＝0.69倍・TG4＝0.44倍</strong>。TG6・TG7が主力の中核のため班①②で15枠を固め、TG4以下の大兵のみ別レーンへ分離します。</div>
        </div>
      </div>
      <div class="grid-3" style="margin-bottom:18px">
        <div class="ui-shot">
          <img src="assets/ui/ui_chenko_skill1_crop.jpg" alt="チェンコ第1スキル">
          <div class="cap"><span class="ui-tag tag-real">実機UI</span><strong>発動するのは「一番左（Slot 1）の第1遠征スキル」のみ！</strong><br>チェンコ『Stand of Arms Lv.5（殺傷+25%）』のように、合流上位4枠がこの左端英雄の第1スキルで決まります。</div>
        </div>
        <div class="ui-shot">
          <img src="assets/ui/ui_rally_panel.png" alt="集結パネル">
          <div class="cap"><span class="ui-tag tag-real">実機UI</span><strong><img src="assets/ui/icon_command_center.png" alt="指揮センター"> 集結（Rally）参加時の注意</strong><br>班①（主砲エース）が立てた集結へ乗る時は、事前に組んだ「攻撃合流プリセット」で1タップ送信。余計な英雄を左に置かないこと！</div>
        </div>
        <div class="ui-shot">
          <img src="assets/ui/ui_garrison_list.png" alt="駐屯リスト">
          <div class="cap"><span class="ui-tag tag-real">実機UI</span><strong><img src="assets/ui/icon_embassy.png" alt="大使館"> 防衛駐屯（Garrison）の差し替え</strong><br>重要拠点を守る際は班①②のTG7/TG6高DTVメンバー＋防衛向き左端英雄（ゴードン/ハワード/サウル等）を核に編成します。</div>
        </div>
      </div>

      <div class="card">
        <h3 style="font-size:1.05rem;font-weight:900;color:var(--gold-lt);margin-bottom:6px">そのまま真似する「Slot 1（一番左）」推奨英雄 vs 絶対禁止（地雷）英雄</h3>
        <p style="font-size:0.86rem;color:#d1d5db">攻撃集結では <strong>「攻撃力 × 殺傷力 × 敵被ダメ増」の異種乗算</strong> を組むと主砲の火力が跳ね上がります（防御・軽減系は<strong>防衛専用</strong>に分離）。開戦前にプリセット1（攻撃合流）・2（防衛）・3（高速回収）へ登録してください。</p>
        <h4 style="margin-top:14px;font-size:0.9rem;color:#7dd3fc">⚔️ 攻撃集結 黄金ジョイナー枠（この中から一番左に1名配置）</h4>
        <div class="hero-strip">{atk_heroes}</div>
        <div class="grid-2" style="margin-top:16px">
          <div>
            <h4 style="font-size:0.9rem;color:#6ee7b7">🛡️ 防衛駐屯 推奨左端（第1スキルが耐久・軽減特化）</h4>
            <div class="hero-strip">{def_heroes}</div>
          </div>
          <div>
            <h4 style="font-size:0.9rem;color:#fca5a5">💣 絶対禁止（合流Slot 1に入れると地雷）</h4>
            <div class="hero-strip">{ban_heroes}</div>
          </div>
        </div>
      </div>
    </section>

    <!-- SECTION 05: TACTICAL MAP -->
    <section id="tactical-map">
      <div class="sec-head">
        <span class="sec-num">05</span>
        <h2>聖剣インタラクティブ戦術マップ ＆ 施設ルール</h2>
      </div>
      <div class="card" style="margin-bottom:18px">
        <div class="filter-bar" style="justify-content:space-between">
          <div>
            <strong style="color:var(--gold-lt)">MPT 作戦動線マップ（11拠点 ＋ 地下貯蔵庫4箇所）</strong>
            <span style="font-size:0.78rem;color:var(--muted);margin-left:8px">※ボタンで各フェーズの狙いを切替</span>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="tab-btn active" data-phase="p1">Phase 1 初動 (残り60:00〜45:00)</button>
            <button type="button" class="tab-btn" data-phase="p2">Phase 2 中央開放 (残り45:00〜20:00)</button>
            <button type="button" class="tab-btn" data-phase="p3">Phase 3 輜重ハイスト (残り20:00〜00:00)</button>
          </div>
        </div>

        <div class="map-board-wrap">
          <img class="base" src="assets/generated/swordland_tactical_map_base.jpg" alt="聖剣戦術マップ">
          <svg id="mapSvg" class="map-svg-overlay" viewBox="0 0 1000 562" preserveAspectRatio="none"></svg>
          <div class="map-pin priority" style="left:50%;top:50%"><img src="assets/swordland/facility_swordshrine.png" alt="聖剣祭壇"><span class="m-lbl">① 聖剣祭壇 (15:00開放)</span></div>
          <div class="map-pin" style="left:50%;top:24%"><img src="assets/swordland/facility_mercenary.png" alt="傭兵駐屯地"><span class="m-lbl">② 傭兵駐屯地 (15:00)</span></div>
          <div class="map-pin" style="left:50%;top:77%"><img src="assets/swordland/facility_reformation.png" alt="教化の間"><span class="m-lbl">③ 教化の間 (15:00/+15%)</span></div>
          <div class="map-pin priority" style="left:34%;top:13%"><div class="bell-emblem" aria-label="鐘楼">🔔</div><span class="m-lbl">⑦ 鐘楼 (占領-50%)★</span></div>
          <div class="map-pin" style="left:66%;top:13%"><img src="assets/swordland/facility_abbey.png" alt="北東修道院"><span class="m-lbl">⑪ 北東・修道院</span></div>
          <div class="map-pin" style="left:25%;top:40%"><img src="assets/swordland/facility_sanctum.png" alt="西聖域"><span class="m-lbl">⑤ 西・聖域</span></div>
          <div class="map-pin" style="left:77%;top:43%"><img src="assets/swordland/facility_abbey.png" alt="中東修道院"><span class="m-lbl">⑨ 中東・修道院</span></div>
          <div class="map-pin" style="left:22%;top:60%"><img src="assets/swordland/facility_abbey.png" alt="中西修道院"><span class="m-lbl">⑧ 中西・修道院</span></div>
          <div class="map-pin" style="left:74%;top:61%"><img src="assets/swordland/facility_sanctum.png" alt="東聖域"><span class="m-lbl">④ 東・聖域</span></div>
          <div class="map-pin" style="left:34%;top:88%"><img src="assets/swordland/facility_abbey.png" alt="南西修道院"><span class="m-lbl">⑩ 南西・修道院</span></div>
          <div class="map-pin priority" style="left:66%;top:88%"><img src="assets/swordland/facility_royal_stables.png" alt="王立厩舎"><span class="m-lbl">⑥ 王立厩舎 (移転-50%)★</span></div>
          <div class="map-pin" style="left:36%;top:30%"><img src="assets/swordland/facility_undercellar.png" alt="地下貯蔵庫"><span class="m-lbl" style="font-size:0.62rem">地下貯蔵庫</span></div>
          <div class="map-pin" style="left:64%;top:30%"><img src="assets/swordland/facility_undercellar.png" alt="地下貯蔵庫"><span class="m-lbl" style="font-size:0.62rem">地下貯蔵庫</span></div>
          <div class="map-pin" style="left:36%;top:70%"><img src="assets/swordland/facility_undercellar.png" alt="地下貯蔵庫"><span class="m-lbl" style="font-size:0.62rem">地下貯蔵庫</span></div>
          <div class="map-pin" style="left:64%;top:70%"><img src="assets/swordland/facility_undercellar.png" alt="地下貯蔵庫"><span class="m-lbl" style="font-size:0.62rem">地下貯蔵庫</span></div>
        </div>
        <div id="phaseDetailBox" class="phase-detail-box"></div>
      </div>

      <div class="grid-3" style="margin-bottom:16px">
        <div class="fac-card"><img src="assets/swordland/facility_royal_stables.png" alt=""><div><h4>王立厩舎 (0:00開放 ★最優先)</h4><p>初回1,200 / +240/m。無料移転CDが <strong>-50%（10分→5分）</strong>。遊撃と輜重回収の回転数が倍増。</p></div></div>
        <div class="fac-card"><img src="assets/swordland/facility_swordshrine.png" alt=""><div><h4>聖剣祭壇 (15:00開放 / 残り45:00)</h4><p>初回 <strong>9,000</strong> / 毎分 <strong>+1,800</strong>。最大得点源。標準軍団2には正面から奪取、クジラ混入時は終盤スイング狙い。</p></div></div>
        <div class="fac-card"><img src="assets/swordland/facility_sanctum.png" alt=""><div><h4>聖域 / サンクタム (0:00開放・東西2棟)</h4><p>初回 <strong>6,000</strong> / 毎分 <strong>+1,200</strong>。中盤の主力ポイント源。班③④で常に相手の手薄な側を踏み替える。</p></div></div>
        <div class="fac-card"><img src="assets/swordland/facility_reformation.png" alt=""><div><h4>教化の間 / 宗教改革所 (15:00開放)</h4><p>初回3,000 / +600/m。戦場全体へ <strong>与ダメ+15% ＆ 被ダメ軽減-15%</strong> バフを付与。祭壇戦の前に確保。</p></div></div>
        <div class="fac-card"><img src="assets/swordland/facility_mercenary.png" alt=""><div><h4>傭兵駐屯地 / キャンプ (15:00開放)</h4><p>初回3,000 / +600/m。占領すると <strong>約7分間隔</strong> で敵保持拠点を自動攻撃して駐屯を削る。</p></div></div>
        <div class="fac-card"><img src="assets/swordland/facility_abbey.png" alt=""><div><h4>鐘楼（🔔 0:00）＆ 修道院（4棟 0:00）</h4><p><strong>鐘楼は占領時間 -50%（3:00→1:30）</strong>。<strong>修道院4棟</strong>は初回3,000/+600/mで多面圧迫の要。</p></div></div>
      </div>

      <div class="grid-4">
        <div class="ui-shot"><img src="assets/swordland/ui_rules_swordshrine.png" alt=""><div class="cap"><span class="ui-tag tag-real">実機UI</span>聖剣祭壇の獲得ポイント表（9,000 / +1,800/m）</div></div>
        <div class="ui-shot"><img src="assets/swordland/ui_rules_stables_buff.png" alt=""><div class="cap"><span class="ui-tag tag-real">実機UI</span>王立厩舎の効果（<img src="assets/ui/icon_teleport.png" alt="移転"> 無料移転CD -50%）</div></div>
        <div class="ui-shot"><img src="assets/swordland/ui_swordshrine_garrison_crop.jpg" alt=""><div class="cap"><span class="ui-tag tag-real">実機UI</span>聖剣拠点の駐屯リスト（左端英雄並び確認）</div></div>
        <div class="ui-shot"><img src="assets/swordland/ui_battle_cluster_march.png" alt=""><div class="cap"><span class="ui-tag tag-real">実機UI</span>戦場マップでの同盟クラスタ集中と連撃マーチ</div></div>
      </div>
    </section>

    <!-- SECTION 06: TIMELINE & HEIST -->
    <section id="timeline">
      <div class="sec-head">
        <span class="sec-num">06</span>
        <h2>60分タイムライン ＆ 50%エスクロー輜重ハイスト</h2>
      </div>
      <div class="grid-2" style="margin-bottom:16px">
        <div class="ui-shot">
          <img src="assets/generated/baggage_heist_scene.jpg" alt="輜重ハイストイメージ">
          <div class="cap"><span class="ui-tag tag-gen">戦術イメージ</span><strong>50%エスクロー輜重ハイスト：</strong>相手が長く握ってポイントが貯まった拠点を終盤に落とすと、保管されていた50%分のポイントが大量の箱になって周囲へドロップ！班④⑤が待機して一斉回収します。</div>
        </div>
        <div class="ui-shot">
          <img src="assets/swordland/ui_swordland_field_crop.jpg" alt="戦場フィールド実機UI">
          <div class="cap"><span class="ui-tag tag-real">実機UI</span><strong>地下貯蔵庫＆ドロップ箱の回収：</strong>地下貯蔵庫やドロップ輜重箱は「1兵マーチ」でも回収可能。主力を割かずに班⑤の高速マーチで根こそぎ拾い切ります。</div>
        </div>
      </div>
      <div class="grid-3">
        <div class="card">
          <h3 style="color:#7dd3fc;font-size:1rem;margin-bottom:6px">⏱️ Phase 1：初動制圧（残り 60:00〜45:00）</h3>
          <p style="font-size:0.85rem">開戦と同時に班①②が <strong>⑦ 鐘楼（占領-50%）</strong> と <strong>⑥ 王立厩舎（移転-50%）</strong> を最速確保。初回占領カウント完了まで守り切り、同時に班③④が東西聖域・修道院4棟へ展開して盤面の主導権を握ります。</p>
        </div>
        <div class="card">
          <h3 style="color:#fcd34d;font-size:1rem;margin-bottom:6px">⚔️ Phase 2：中央決戦（残り 45:00〜20:00）</h3>
          <p style="font-size:0.85rem">残り45:00で <strong>祭壇・教化の間・傭兵駐屯地</strong> が開放！教化の間（全軍±15%）を先取りし、班①のダブル集結で聖剣祭壇を制圧。<strong>残り22:00以降は12分退場回復が厳禁</strong>（戦場へ戻れなくなるため）な点に全員注意！</p>
        </div>
        <div class="card">
          <h3 style="color:#fca5a5;font-size:1rem;margin-bottom:6px">📦 Phase 3：輜重ハイスト（残り 20:00〜00:00）</h3>
          <p style="font-size:0.85rem">残り15〜5分で相手の高蓄積拠点を班①②が狙い撃ちし、飛び散った50%エスクロー箱を班④⑤が一斉回収。万一クジラ混入で接戦でもここで大逆転可能、優勢なら得失点差を最大化して終了0秒まで走り切ります。</p>
        </div>
      </div>
    </section>

    <!-- SECTION 07: ENEMY ANALYSIS -->
    <section id="enemy-risk">
      <div class="sec-head">
        <span class="sec-num">07</span>
        <h2>相手 <code>#1416 [PHX]</code>（PHOENIX）分析 ＆ データ開示</h2>
      </div>
      <div class="grid-2" style="margin-bottom:16px">
        <div class="card">
          <h3 style="font-size:0.95rem;color:#e9d5ff;margin-bottom:10px">🎯 PHX 軍団2 標準想定 (#31〜#60帯 PCS上位10名)</h3>
          <div class="table-wrap" style="max-height:380px">
            <table style="min-width:460px">
              <thead>
                <tr><th>#</th><th>プレイヤー名</th><th>TG(火炉)</th><th>PCS</th><th>DTV</th><th>推定兵力</th></tr>
              </thead>
              <tbody id="oppL2Body"></tbody>
            </table>
          </div>
          <p style="font-size:0.77rem;color:var(--muted);margin-top:8px">※PHX総戦力#31〜#60帯の最高PCSは487（Mad Max）。MPT主砲5名（515〜721）が全員上回る構成です。</p>
        </div>

        <div class="card">
          <h3 style="font-size:0.95rem;color:#fca5a5;margin-bottom:10px">🚨 軍団1警戒リスト：PHX全体 Top 5 クジラ（混入時注意）</h3>
          <div class="table-wrap" style="max-height:380px">
            <table style="min-width:460px">
              <thead>
                <tr><th>#</th><th>プレイヤー名</th><th>TG(火炉)</th><th>PCS</th><th>DTV</th><th>推定兵力</th></tr>
              </thead>
              <tbody id="oppAlertBody"></tbody>
            </table>
          </div>
          <p style="font-size:0.77rem;color:#fecaca;margin-top:8px">※通常は軍団1所属ですが、もし戦場にこの5名（特にTG8の2名）が見えたら、その駐屯拠点だけは避けて他10拠点でポイント勝ちしてください。</p>
        </div>
      </div>

      <div class="card">
        <h3 style="font-size:0.95rem;color:var(--gold-lt);margin-bottom:8px">🔍 MightPulse データ取得・信頼度フラグ開示</h3>
        <p style="font-size:0.83rem;color:#d1d5db;margin-bottom:10px">
          データ基準日時: <code>{html.escape(gen_at)}</code>｜スコアリング規格: <code>pvp_two_axis_scorer.py</code>（2軸直交化モデル）
        </p>
        <div class="chip-wrap">
          <span class="badge b-band1">#1354 [MPT] 全75名: Flag A={self_flags["A"]} / B={self_flags["B"]} / C={self_flags["C"]} / D={self_flags["D"]}</span>
          <span class="badge b-band3">#1416 [PHX] 全97名: Flag A={opp_flags["A"]} / B={opp_flags["B"]} / C={opp_flags["C"]} / D={opp_flags["D"]}</span>
          <span class="badge b-band2">300M+未計測リスク: MPT 0名 / PHX 0名（高戦力帯は100%計測済）</span>
        </div>
      </div>
    </section>

    <footer>
      <p>#1354 [MPT] マッスルパーティー 聖剣頂上リーグ作戦ポータル（対 #1416 [PHX] 軍団2）｜編成シミュレーターはブラウザ内（localStorage / URLハッシュ）で完結し、外部へ個人情報を送信しません。</p>
    </footer>
  </main>

  <div id="toastBox" class="toast-box" role="status" aria-live="polite"></div>

  <script>
    {js_data}
    {interactive_js}
  </script>
</body>
</html>
"""


def build_readme(scores: dict[str, Any]) -> str:
    self_top = scores["self_top30"]
    opp_l2 = scores["opp_legion2_std"]
    opp_top = scores["opp_top30_alert"]
    self_kid = int(scores.get("match_meta", {}).get("self_kid", 1354))
    tg_ref = compute_tg_ref(self_kid)
    opp_mid = summarize_slice(
        "#1416 [PHX] 中堅・混成警戒 (#16〜#45)",
        "PHX 混成警戒",
        "",
        scores["opp_all"][15:45],
        tg_ref=tg_ref,
    )
    return f"""# #1354 [MPT] 軍団1 vs #1416 [PHX] 軍団2 — 聖剣頂上リーグ データ＆作戦ポータル

- **生成日時**: `{scores.get("generated_at", "")}`
- **サーバー基準世代**: `TG_REF = {tg_ref}`（`#{self_kid}` 帯：TG6主力基準・TG7最上位）
- **正本スコアJSON**: `data/swordland/1354_mpt_vs_1416_phx/mpt_vs_phx_scores.json`
- **ビルドスクリプト**: `scripts/build_mpt_vs_phx_portal_html.py`
- **出力ポータルHTML**: `web_apps/mpt_vs_phx_guide/index.html`

## 戦力サマリー（2軸PvPスコア比較）

| 対象 | 人数 | 平均PCS | Top 4 PCS | #5〜10 PCS | #11+ PCS | 平均DTV | 推定兵力 (`Troop_M`) | 世代補正 実効耐久 (`EGC_M`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **#1354 [MPT] 初期Top30** | 30 / 75 | **{self_top["avg_pcs_top_n"]}** | **{self_top["avg_pcs_top4"]}** | **{self_top["avg_pcs_5_10"]}** | **{self_top["avg_pcs_11_plus"]}** | **{self_top["avg_dtv_top_n"]}** | **{self_top["total_troop_m_top_n"]:,.1f}M** | **{self_top["total_egc_m_top_n"]:,.1f}M** |
| #1416 [PHX] 軍団2 標準想定 (#31〜#60) | 30 / 97 | {opp_l2["avg_pcs_top_n"]} | {opp_l2["avg_pcs_top4"]} | {opp_l2["avg_pcs_5_10"]} | {opp_l2["avg_pcs_11_plus"]} | {opp_l2["avg_dtv_top_n"]} | {opp_l2["total_troop_m_top_n"]:,.1f}M | {opp_l2["total_egc_m_top_n"]:,.1f}M |
| #1416 [PHX] 中堅・混成警戒 (#16〜#45) | 30 / 97 | {opp_mid["avg_pcs"]} | {opp_mid["avg_pcs_top4"]} | {opp_mid["avg_pcs_5_10"]} | {opp_mid["avg_pcs_11_plus"]} | {opp_mid["avg_dtv"]} | {opp_mid["total_troop_m"]:,.1f}M | {opp_mid["total_egc_m"]:,.1f}M |
| #1416 [PHX] 軍団1 フル主力警戒 (#1〜#30) | 30 / 97 | {opp_top["avg_pcs_top_n"]} | {opp_top["avg_pcs_top4"]} | {opp_top["avg_pcs_5_10"]} | {opp_top["avg_pcs_11_plus"]} | {opp_top["avg_dtv_top_n"]} | {opp_top["total_troop_m_top_n"]:,.1f}M | {opp_top["total_egc_m_top_n"]:,.1f}M |

## インタラクティブ編成シミュレーター主な機能

1. **全75名の3状態切替（参戦最大30枠 / 控え最大20枠 / 不参加）** と上限超過トースト警告
2. **検索・状態フィルタ・班フィルタ・ソート（PCS / TG / DTV / 推定兵力 / Join）**
3. **ワンクリックプリセット**（PCS上位30名 / TG優先30名 / DTV優先30名 / リセット / URLハッシュ共有コピー）＋ `localStorage` (`mpt_vs_phx_roster_v1`) 自動保存
4. **リアルタイム再計算＆連動描画**：KPI・勝敗診断・班①〜⑤自動配属・Chart.js 2グラフ・相手PHX 3想定プリセット切替

## 再ビルド手順

```powershell
python scripts/build_mpt_vs_phx_portal_html.py
```
"""


def run_self_checks(html_text: str, readme_text: str, local_assets: set[str]) -> None:
    # 1. Check forbidden legacy strings
    for label, text in (("index.html", html_text), ("README.md", readme_text)):
        for tok in FORBIDDEN_TOKENS:
            if tok in text:
                raise RuntimeError(f"Forbidden legacy token '{tok}' found in {label}!")

    # 2. Check all referenced assets exist
    refs = sorted(set(re.findall(r'assets/[A-Za-z0-9_./-]+', html_text)))
    missing = [r for r in refs if r not in local_assets]
    if missing:
        raise RuntimeError(f"Missing referenced asset files: {missing}")

    print(f"[SELF-CHECK PASS] Zero legacy tokens; all {len(refs)} referenced assets verified on disk.")


def main() -> None:
    scores = json.loads(SCORES_PATH.read_text(encoding="utf-8"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    local_assets = sync_assets()

    html_text = build_portal(scores)
    readme_text = build_readme(scores)
    run_self_checks(html_text, readme_text, local_assets)

    (OUT_DIR / "index.html").write_text(html_text, encoding="utf-8")
    (OUT_DIR / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    README_PATH.write_text(readme_text, encoding="utf-8")

    print(f"Built {OUT_DIR / 'index.html'} ({len(html_text):,} chars)")
    print(f"Built {OUT_DIR / 'robots.txt'}")
    print(f"Built {README_PATH} ({len(readme_text):,} chars)")


if __name__ == "__main__":
    main()
