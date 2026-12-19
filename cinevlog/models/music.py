"""
Unified Music / BGM generation interface:
1. 'procedural' (Default, MIT license, commercial-safe): Pure-NumPy beat-accurate BGM synthesizer
   - 'tropical_120bpm': 120 BPM Tropical House with sidechain pump
   - 'acoustic_108bpm': 108 BPM Sunny Acoustic Guitar & Indie Travel Folk
   - 'lofi_96bpm': 96 BPM Warm Rhodes Lo-Fi Chill
2. 'baocut-yue2': Local YuE2 3B generative music model via BaoCut CLI (CC-BY-NC-4.0 non-commercial)
"""

import json
import math
import os
import subprocess
from typing import Any, Dict, Optional

from ..bgm import (
    generate_acoustic_folk_bgm,
    generate_lofi_vlog_bgm,
    generate_upbeat_tropical_house_bgm,
)
from .registry import resolve_baocut_bin


def infer_style_bpm(style: str) -> float:
    """Return the natural default BPM for a named BGM style."""
    s = (style or "").lower()
    if any(token in s for token in ("lofi", "96", "chill")):
        return 96.0
    if any(token in s for token in ("acoustic", "folk", "guitar", "108", "daily")):
        return 108.0
    return 120.0


def generate_music_track(
    out_wav: str,
    duration_sec: float = 90.0,
    backend: str = "procedural",
    style: str = "tropical_120bpm",
    prompt: str = "upbeat tropical travel vlog instrumental, warm marimba, crisp drums, 120 bpm",
    bpm: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Generate a background music WAV track of the requested duration.

    ``bpm`` is the beat grid used by the procedural synthesizers. When omitted,
    each style keeps its documented default (120 BPM tropical or 96 BPM lo-fi).
    """
    out_abs = os.path.abspath(out_wav)
    os.makedirs(os.path.dirname(out_abs) or ".", exist_ok=True)
    chosen = backend.lower().strip()
    requested_bpm = None if bpm is None else float(bpm)
    if requested_bpm is not None and (not math.isfinite(requested_bpm) or requested_bpm <= 0):
        raise ValueError(f"BPM must be a positive finite number, got {bpm!r}.")

    if chosen == "procedural":
        s_low = style.lower()
        if any(token in s_low for token in ("lofi", "96", "chill")):
            effective_bpm = requested_bpm if requested_bpm is not None else 96.0
            generate_lofi_vlog_bgm(out_abs, duration_sec=duration_sec, bpm=effective_bpm)
        elif any(token in s_low for token in ("acoustic", "folk", "guitar", "108", "daily")):
            effective_bpm = requested_bpm if requested_bpm is not None else 108.0
            generate_acoustic_folk_bgm(out_abs, duration_sec=duration_sec, bpm=effective_bpm)
        else:
            effective_bpm = requested_bpm if requested_bpm is not None else 120.0
            generate_upbeat_tropical_house_bgm(out_abs, duration_sec=duration_sec, bpm=effective_bpm)
        return {
            "wav": out_abs,
            "duration": duration_sec,
            "bpm": effective_bpm,
            "backend": "procedural",
            "license": "MIT (Commercial-Safe)",
        }

    if chosen in ("baocut-yue2", "yue2", "baocut"):
        baocut_bin = resolve_baocut_bin()
        if not baocut_bin:
            raise RuntimeError("BaoCut CLI not found for YuE2-3B music generation.")

        print(
            "[Notice] YuE2-3B weights are licensed under CC-BY-NC-4.0 (Non-Commercial). "
            "Use `--bgm-backend procedural` for commercial videos."
        )
        work_dir = os.path.dirname(out_abs) or "."
        out_name = os.path.basename(out_abs)
        effective_bpm = requested_bpm if requested_bpm is not None else 120.0
        if requested_bpm is not None:
            prompt = f"{prompt}, {effective_bpm:g} bpm"
        cmd = [
            baocut_bin, "music", prompt,
            "--model", "yue2-3b@audio-cpp-q8",
            "--duration", str(int(round(duration_sec))),
            "--json",
        ]
        use_shell = os.name == "nt" and baocut_bin.lower().endswith(".cmd")
        res = subprocess.run(cmd, cwd=work_dir, capture_output=True, text=True, encoding="utf-8", shell=use_shell)
        if res.returncode != 0:
            raise RuntimeError(f"BaoCut YuE2 failed: {res.stderr or res.stdout}")

        lines = [l.strip() for l in res.stdout.splitlines() if l.strip().startswith("{")]
        data = json.loads(lines[-1])
        outputs = (
            data.get("result", {}).get("outputs", [])
            or data.get("result", {}).get("job", {}).get("outputs", [])
        )
        art_id = outputs[0]["artifactId"]
        subprocess.run(
            [baocut_bin, "artifacts", "save", "--artifact-id", art_id, "--path", out_name, "--overwrite", "--json"],
            cwd=work_dir,
            capture_output=True,
            shell=use_shell,
            check=True,
        )
        return {
            "wav": out_abs,
            "duration": duration_sec,
            "bpm": effective_bpm,
            "backend": "baocut-yue2",
            "license": "CC-BY-NC-4.0 (Non-Commercial)",
        }

    raise ValueError(f"Unknown music backend: {backend}")
