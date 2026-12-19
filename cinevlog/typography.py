"""
Cinematic Editorial Typography, Travel Vibe Color Grading & Kinetic HUD Renderer:
- Landscape (16:9), Portrait (9:16 Xiaohongshu/Douyin/Reels), and Classic (4:3) responsive layouts
- Frosted-glass blurred ambient backdrop for mixed vertical/horizontal travel clips
- Travel Color Vibe Presets ('film', 'summer', 'sunset', 'cinema', 'clean')
- Multi-line auto-wrapping bilingual documentary subtitles & chapter cards
- Gentle Ken Burns micro-drift, warm golden film flash & spring zoom punch-in
"""

import math
import os
import subprocess
from typing import Dict, List, Optional, Tuple
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .cv_engine import compute_stabilization_corrections, warp_stabilized_frame
from .fonts import load_editorial_font


VIBE_PRESETS: Dict[str, Dict[str, str]] = {
    "film": {
        "label": "胶片暖阳 (Kodak/Fuji Warm Film)",
        "ffmpeg": (
            "eq=saturation=1.08:contrast=1.03:brightness=0.015:gamma=1.04,"
            "colorbalance=rs=0.03:gs=0.01:bs=-0.03:rm=0.04:gm=0.01:bm=-0.03:rh=0.06:gh=0.03:bh=-0.05,"
            "vignette=PI/7"
        ),
    },
    "summer": {
        "label": "夏日清透 (Airy Coastal & Street)",
        "ffmpeg": (
            "eq=saturation=1.16:contrast=1.03:brightness=0.025:gamma=1.05,"
            "colorbalance=rs=-0.02:gs=0.02:bs=0.04:rm=-0.01:gm=0.02:bm=0.03:rh=0.02:gh=0.03:bh=0.04"
        ),
    },
    "sunset": {
        "label": "落日余晖 (Golden Hour Amber)",
        "ffmpeg": (
            "eq=saturation=1.15:contrast=1.05:brightness=0.01:gamma=1.02,"
            "colorbalance=rs=0.05:gs=0.01:bs=-0.05:rm=0.07:gm=0.02:bm=-0.06:rh=0.08:gh=0.04:bh=-0.06,"
            "vignette=PI/6"
        ),
    },
    "cinema": {
        "label": "电影质感 (Modern Travel Cinema)",
        "ffmpeg": (
            "eq=saturation=1.11:contrast=1.04:brightness=0.01,"
            "colorbalance=rs=0.02:bs=-0.02:rh=0.03:bh=-0.02"
        ),
    },
    "clean": {
        "label": "原片直出 (Clean Natural)",
        "ffmpeg": "eq=saturation=1.02:contrast=1.01",
    },
}


def get_vibe_filter_chain(vibe: str = "cinema") -> str:
    """Return the FFmpeg video color-grading filter string for a named travel vibe."""
    key = (vibe or "cinema").lower().strip()
    if key in VIBE_PRESETS:
        return VIBE_PRESETS[key]["ffmpeg"]
    return VIBE_PRESETS["cinema"]["ffmpeg"]


def resolve_aspect_dimensions(
    aspect: Optional[str] = None,
    width: Optional[int] = None,
    height: Optional[int] = None,
) -> Tuple[int, int]:
    """Resolve output (width, height) from an aspect ratio preset and optional explicit dimensions."""
    asp = (aspect or "").strip().lower()
    w = int(width) if width else 0
    h = int(height) if height else 0

    if asp in ("9:16", "portrait", "vertical"):
        if w > 0 and h > 0:
            return (min(w, h), max(w, h))
        return (1080, 1920)
    if asp in ("4:3",):
        if w > 0 and h > 0 and w != 1920:
            return (w, h)
        return (1440, 1080)
    if asp in ("1:1", "square"):
        side = min(w, h) if (w > 0 and h > 0) else 1080
        return (side, side)
    # Default 16:9 landscape
    if w > 0 and h > 0:
        return (w, h)
    return (1920, 1080)


def draw_tracked_text(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font,
    fill,
    tracking: int = 0,
    stroke_width: int = 0,
    stroke_fill=None,
) -> None:
    """Draw text with custom character letter-spacing (tracking) for cinematic editorial styling."""
    if tracking == 0:
        draw.text((x, y), text, font=font, fill=fill, stroke_width=stroke_width, stroke_fill=stroke_fill)
        return
    cur_x = x
    for ch in text:
        draw.text((cur_x, y), ch, font=font, fill=fill, stroke_width=stroke_width, stroke_fill=stroke_fill)
        bbox = draw.textbbox((0, 0), ch, font=font)
        cur_x += (bbox[2] - bbox[0]) + tracking


def measure_tracked_text(draw: ImageDraw.ImageDraw, text: str, font, tracking: int = 0) -> Tuple[int, int]:
    if not text:
        return 0, 0
    total_w = 0
    max_h = 0
    for i, ch in enumerate(text):
        bbox = draw.textbbox((0, 0), ch, font=font)
        total_w += bbox[2] - bbox[0]
        if i < len(text) - 1:
            total_w += tracking
        max_h = max(max_h, bbox[3] - bbox[1])
    return total_w, max_h


def wrap_tracked_lines(
    draw: ImageDraw.ImageDraw,
    text: str,
    font,
    max_width: int,
    tracking: int = 0,
    max_lines: int = 2,
) -> List[str]:
    """Wrap CJK or Latin text cleanly so subtitles and titles never clip off screen."""
    cleaned = " ".join((text or "").strip().split())
    if not cleaned:
        return []
    full_w, _ = measure_tracked_text(draw, cleaned, font, tracking=tracking)
    if full_w <= max_width or max_lines <= 1:
        return [cleaned]

    has_spaces = " " in cleaned and sum(1 for c in cleaned if ord(c) < 128) > len(cleaned) * 0.6
    tokens = cleaned.split(" ") if has_spaces else list(cleaned)
    sep = " " if has_spaces else ""

    lines: List[str] = []
    cur = ""
    for tok in tokens:
        cand = f"{cur}{sep}{tok}" if cur else tok
        w, _ = measure_tracked_text(draw, cand, font, tracking=tracking)
        if w <= max_width or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = tok
            if len(lines) >= max_lines - 1:
                # Put remainder into last line
                idx_after = tokens.index(tok) if has_spaces else None
                break

    if len(lines) < max_lines and cur:
        # Rebuild remainder accurately if we broke early
        consumed = sep.join(lines)
        if len(lines) == max_lines - 1:
            rem = cleaned[len(consumed):].strip() if not has_spaces else cleaned[len(consumed):].strip()
            if rem:
                cur = rem
        # Truncate softly with ellipsis only if even the final line exceeds max_width * 1.12
        while len(cur) > 4 and measure_tracked_text(draw, cur, font, tracking=tracking)[0] > int(max_width * 1.06):
            cur = cur[:-2].rstrip() + "…"
        lines.append(cur)

    return lines[:max_lines]


def _alpha_y_band(rgba_layer: Optional[np.ndarray], pad: int = 38) -> Tuple[int, int]:
    """Find the vertical [y0, y1) bounding slice containing non-zero alpha pixels."""
    if rgba_layer is None:
        return (0, 0)
    ys = np.where(np.max(rgba_layer[:, :, 3], axis=1) > 0)[0]
    if len(ys) == 0:
        return (0, 0)
    return (max(0, int(ys[0]) - pad), min(rgba_layer.shape[0], int(ys[-1]) + pad + 1))


def render_cinematic_hud_layers(
    width: int,
    height: int,
    tag_text: str = "",
    sub_text: str = "",
    en_sub_text: str = "",
    chapter_info: Optional[Tuple[str, str, str]] = None,
    geo_prefix: str = "CINEVLOG 4K",
) -> Tuple[np.ndarray, np.ndarray, Optional[np.ndarray]]:
    """
    Pre-render 3 separate transparent RGBA layers for per-frame spring animation,
    automatically adapting layout & multi-line wrapping for 16:9 landscape and 9:16 portrait:
      1. top_hud_rgba: Top-left editorial magazine geo-stamp
      2. bottom_sub_rgba: Bottom bilingual documentary subtitle
      3. center_chap_rgba: Center editorial chapter poster card (optional)
    """
    is_portrait = height > width
    ref_dim = width if is_portrait else height
    ui_scale = max(0.62, min(1.25, ref_dim / 1080.0))

    def _sz(px: int) -> int:
        return max(11, int(round(px * ui_scale)))

    # --- 1. Top-Left Editorial Magazine Geo-Stamp ---
    top_img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    if tag_text:
        font_meta = load_editorial_font("meta", _sz(18 if is_portrait else 17))
        font_loc = load_editorial_font("serif", _sz(30 if is_portrait else 28), variation="SemiBold")

        parts = [p.strip() for p in tag_text.split("·")]
        if len(parts) >= 2:
            meta_str = f"{geo_prefix}  //  {parts[0]}"
            loc_str = " · ".join(parts[1:])
        else:
            meta_str = f"{geo_prefix}  //  TRAVELOGUE"
            loc_str = tag_text

        shadow_top = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(shadow_top)
        x0 = int(round(width * (0.055 if is_portrait else 0.038)))
        y0 = int(round(height * (0.062 if is_portrait else 0.061)))
        bar_len = _sz(56)
        sdraw.rectangle([x0, y0 + 2, x0 + max(2, _sz(3)), y0 + bar_len], fill=(0, 0, 0, 180))
        draw_tracked_text(sdraw, x0 + _sz(18), y0, meta_str, font_meta, fill=(0, 0, 0, 200), tracking=max(1, _sz(3)))
        draw_tracked_text(sdraw, x0 + _sz(18), y0 + _sz(24), loc_str, font_loc, fill=(0, 0, 0, 220), tracking=max(1, _sz(4)))
        shadow_top = shadow_top.filter(ImageFilter.GaussianBlur(radius=max(2, _sz(5))))
        top_img = Image.alpha_composite(top_img, shadow_top)

        tdraw = ImageDraw.Draw(top_img)
        tdraw.rectangle([x0, y0 + 2, x0 + max(2, _sz(3)), y0 + bar_len], fill=(245, 158, 11, 245))
        dot_r = max(4, _sz(8))
        tdraw.ellipse([x0 + _sz(18), y0 + _sz(5), x0 + _sz(18) + dot_r, y0 + _sz(5) + dot_r], fill=(245, 158, 11, 255))
        draw_tracked_text(tdraw, x0 + _sz(32), y0, meta_str, font_meta, fill=(226, 232, 240, 232), tracking=max(1, _sz(3)))
        draw_tracked_text(tdraw, x0 + _sz(18), y0 + _sz(23), loc_str, font_loc, fill=(255, 255, 255, 250), tracking=max(1, _sz(4)))

    # --- 2. Bottom Cinematic Bilingual Subtitle (with Multi-Line Safe Wrapping) ---
    sub_img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    if sub_text:
        font_cn = load_editorial_font("sans", _sz(38 if is_portrait else 36), variation="Medium")
        font_en = load_editorial_font("italic", _sz(21 if is_portrait else 20))
        cn_track = max(1, _sz(3))
        en_track = 1
        max_sub_w = int(width * (0.84 if is_portrait else 0.82))

        measure_draw = ImageDraw.Draw(sub_img)
        cn_lines = wrap_tracked_lines(measure_draw, sub_text, font_cn, max_sub_w, tracking=cn_track, max_lines=2)
        en_lines = (
            wrap_tracked_lines(measure_draw, en_sub_text, font_en, max_sub_w, tracking=en_track, max_lines=2)
            if en_sub_text
            else []
        )

        cn_line_h = _sz(44 if is_portrait else 42)
        en_line_h = _sz(25)
        total_block_h = len(cn_lines) * cn_line_h + (len(en_lines) * en_line_h + _sz(6) if en_lines else 0)
        # In 9:16 portrait, keep subtitles in comfortable lower-third safe zone above app overlays
        bottom_margin = int(height * (0.155 if is_portrait else 0.068))
        base_y = max(_sz(120), height - bottom_margin - total_block_h)

        shadow_sub = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        sh_draw = ImageDraw.Draw(shadow_sub)
        sdraw = ImageDraw.Draw(sub_img)

        cur_y = base_y
        for line in cn_lines:
            lw, _ = measure_tracked_text(measure_draw, line, font_cn, tracking=cn_track)
            lx = (width - lw) // 2
            draw_tracked_text(
                sh_draw, lx, cur_y + 3, line, font_cn,
                fill=(0, 0, 0, 235), tracking=cn_track, stroke_width=max(2, _sz(4)), stroke_fill=(0, 0, 0, 220),
            )
            cur_y += cn_line_h

        if en_lines:
            cur_y += _sz(4)
            for eline in en_lines:
                ew, _ = measure_tracked_text(measure_draw, eline, font_en, tracking=en_track)
                ex = (width - ew) // 2
                draw_tracked_text(
                    sh_draw, ex, cur_y + 2, eline, font_en,
                    fill=(0, 0, 0, 220), tracking=en_track, stroke_width=max(2, _sz(3)), stroke_fill=(0, 0, 0, 200),
                )
                cur_y += en_line_h

        shadow_sub = shadow_sub.filter(ImageFilter.GaussianBlur(radius=max(3, _sz(6))))
        sub_img = Image.alpha_composite(sub_img, shadow_sub)
        sdraw = ImageDraw.Draw(sub_img)

        cur_y = base_y
        for line in cn_lines:
            lw, _ = measure_tracked_text(sdraw, line, font_cn, tracking=cn_track)
            lx = (width - lw) // 2
            draw_tracked_text(
                sdraw, lx, cur_y, line, font_cn,
                fill=(255, 255, 255, 252), tracking=cn_track, stroke_width=1, stroke_fill=(15, 23, 42, 190),
            )
            cur_y += cn_line_h

        if en_lines:
            cur_y += _sz(4)
            for eline in en_lines:
                ew, _ = measure_tracked_text(sdraw, eline, font_en, tracking=en_track)
                ex = (width - ew) // 2
                draw_tracked_text(sdraw, ex, cur_y, eline, font_en, fill=(253, 230, 138, 238), tracking=en_track)
                cur_y += en_line_h

    # --- 3. Center Editorial Magazine Chapter Title Card ---
    chap_img = None
    if chapter_info and len(chapter_info) >= 3:
        chap_cn, chap_en, chap_num = chapter_info[0], chapter_info[1], chapter_info[2]
        chap_img = Image.new("RGBA", (width, height), (0, 0, 0, 0))

        sh_chap = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        cdraw_sh = ImageDraw.Draw(sh_chap)

        font_num = load_editorial_font("meta", _sz(20))
        big_px = _sz(64 if is_portrait else 68)
        chap_track = max(4, _sz(12 if is_portrait else 14))
        font_big_cn = load_editorial_font("serif", big_px, variation="Bold")
        max_chap_w = int(width * 0.84)
        while big_px > _sz(34) and measure_tracked_text(cdraw_sh, chap_cn, font_big_cn, tracking=chap_track)[0] > max_chap_w:
            big_px -= 4
            chap_track = max(2, chap_track - 2)
            font_big_cn = load_editorial_font("serif", big_px, variation="Bold")

        font_big_en = load_editorial_font("italic", _sz(26 if is_portrait else 28))

        num_w, _ = measure_tracked_text(cdraw_sh, chap_num, font_num, tracking=max(3, _sz(7)))
        cn_w, cn_h = measure_tracked_text(cdraw_sh, chap_cn, font_big_cn, tracking=chap_track)
        en_w, _ = measure_tracked_text(cdraw_sh, chap_en, font_big_en, tracking=max(1, _sz(3)))

        y_mid = int(height * (0.44 if is_portrait else 0.45))
        draw_tracked_text(cdraw_sh, (width - num_w) // 2, y_mid - _sz(38), chap_num, font_num, fill=(0, 0, 0, 220), tracking=max(3, _sz(7)))
        draw_tracked_text(
            cdraw_sh, (width - cn_w) // 2, y_mid, chap_cn, font_big_cn,
            fill=(0, 0, 0, 240), tracking=chap_track, stroke_width=max(3, _sz(6)), stroke_fill=(0, 0, 0, 200),
        )
        draw_tracked_text(cdraw_sh, (width - en_w) // 2, y_mid + cn_h + _sz(20), chap_en, font_big_en, fill=(0, 0, 0, 220), tracking=max(1, _sz(3)))
        sh_chap = sh_chap.filter(ImageFilter.GaussianBlur(radius=max(4, _sz(10))))
        chap_img = Image.alpha_composite(chap_img, sh_chap)

        cdraw = ImageDraw.Draw(chap_img)
        nx = (width - num_w) // 2
        rule_len = _sz(52)
        rule_y = y_mid - _sz(27)
        if nx - rule_len - 16 > 24:
            cdraw.line([(nx - rule_len - 14, rule_y), (nx - 14, rule_y)], fill=(245, 158, 11, 230), width=2)
            cdraw.line([(nx + num_w + 14, rule_y), (nx + num_w + rule_len + 14, rule_y)], fill=(245, 158, 11, 230), width=2)
        draw_tracked_text(cdraw, nx, y_mid - _sz(38), chap_num, font_num, fill=(253, 230, 138, 245), tracking=max(3, _sz(7)))
        draw_tracked_text(cdraw, (width - cn_w) // 2, y_mid, chap_cn, font_big_cn, fill=(255, 255, 255, 255), tracking=chap_track)
        draw_tracked_text(cdraw, (width - en_w) // 2, y_mid + cn_h + _sz(20), chap_en, font_big_en, fill=(241, 245, 249, 235), tracking=max(1, _sz(3)))

    return np.array(top_img), np.array(sub_img), (np.array(chap_img) if chap_img is not None else None)


def composite_animated_layer(
    bgr_frame: np.ndarray,
    rgba_layer: Optional[np.ndarray],
    y_band: Tuple[int, int],
    opacity: float = 1.0,
    dx: int = 0,
    dy: int = 0,
) -> np.ndarray:
    """Alpha-blend an RGBA band onto a BGR video frame with pixel translation (dx, dy) and opacity."""
    if rgba_layer is None or opacity <= 0.01:
        return bgr_frame
    h, w = bgr_frame.shape[:2]
    y0, y1 = max(0, y_band[0]), min(h, y_band[1])

    src_y0 = max(0, y0 - dy)
    src_y1 = min(h, y1 - dy)
    dst_y0 = src_y0 + dy
    dst_y1 = src_y1 + dy
    if src_y1 <= src_y0 or dst_y1 <= dst_y0 or dst_y1 > h or dst_y0 < 0:
        return bgr_frame

    src_x0 = max(0, -dx)
    src_x1 = min(w, w - dx)
    dst_x0 = src_x0 + dx
    dst_x1 = src_x1 + dx
    if src_x1 <= src_x0 or dst_x1 <= dst_x0:
        return bgr_frame

    sub_rgba = rgba_layer[src_y0:src_y1, src_x0:src_x1]
    alpha = (sub_rgba[:, :, 3:4].astype(np.float32) / 255.0) * float(opacity)
    if np.max(alpha) <= 0.005:
        return bgr_frame

    sub_bgr = bgr_frame[dst_y0:dst_y1, dst_x0:dst_x1].astype(np.float32)
    sub_rgb = sub_rgba[:, :, :3][:, :, ::-1].astype(np.float32)
    bgr_frame[dst_y0:dst_y1, dst_x0:dst_x1] = (sub_bgr * (1.0 - alpha) + sub_rgb * alpha).astype(np.uint8)
    return bgr_frame


def apply_cinematic_bars_and_scrim(bgr_frame: np.ndarray, bar_h: int = 40) -> np.ndarray:
    """Apply widescreen letterbox bars (when bar_h > 0) and subtle top/bottom readability scrims."""
    h, w = bgr_frame.shape[:2]
    is_portrait = h > w
    if is_portrait:
        top_scrim_h = min(int(h * 0.14), h // 4)
        if top_scrim_h > 8:
            t_grad = np.linspace(0.72, 1.0, top_scrim_h, dtype=np.float32).reshape((top_scrim_h, 1, 1))
            bgr_frame[:top_scrim_h] = (bgr_frame[:top_scrim_h].astype(np.float32) * t_grad).astype(np.uint8)
        bot_scrim_h = min(int(h * 0.28), h // 2)
        if bot_scrim_h > 10:
            b_grad = np.linspace(1.0, 0.56, bot_scrim_h, dtype=np.float32).reshape((bot_scrim_h, 1, 1))
            bgr_frame[h - bot_scrim_h :] = (bgr_frame[h - bot_scrim_h :].astype(np.float32) * b_grad).astype(np.uint8)
        return bgr_frame

    grad_h = min(150, max(10, h - bar_h * 2 - 10))
    y_start = h - bar_h - grad_h
    if y_start > bar_h:
        grad = np.linspace(1.0, 0.58, grad_h, dtype=np.float32).reshape((grad_h, 1, 1))
        bgr_frame[y_start : h - bar_h] = (
            bgr_frame[y_start : h - bar_h].astype(np.float32) * grad
        ).astype(np.uint8)
    if bar_h > 0:
        bgr_frame[:bar_h, :] = 0
        bgr_frame[h - bar_h :, :] = 0
    return bgr_frame


def ease_out_cubic(x: float) -> float:
    x = float(np.clip(x, 0.0, 1.0))
    return 1.0 - (1.0 - x) ** 3


def _atempo_chain(speed_factor: float) -> str:
    """Build an FFmpeg atempo chain whose product equals the requested speed."""
    if not math.isfinite(speed_factor) or speed_factor <= 0:
        raise ValueError(f"speed_factor must be a positive finite number, got {speed_factor!r}")
    factors = []
    remaining = float(speed_factor)
    while remaining < 0.5:
        factors.append(0.5)
        remaining /= 0.5
    while remaining > 2.0:
        factors.append(2.0)
        remaining /= 2.0
    if abs(remaining - 1.0) > 1e-6:
        factors.append(remaining)
    return ",".join(f"atempo={factor:.8g}" for factor in factors) or "anull"


def render_cinematic_segment(
    video_path: str,
    start_sec: float,
    target_dur: float,
    out_mp4: str,
    tag_text: str = "",
    sub_text: str = "",
    en_sub_text: str = "",
    chapter_info: Optional[Tuple[str, str, str]] = None,
    geo_prefix: str = "CINEVLOG 4K",
    speed_factor: float = 1.0,
    white_flash: bool = False,
    punch_in: bool = False,
    stabilize: bool = True,
    width: int = 1920,
    height: int = 1080,
    fps: int = 30,
    ambient_vol: Optional[float] = None,
    drift: str = "none",
    bg_fill: str = "blur",
    letterbox: Optional[bool] = None,
) -> bool:
    """
    Decode, OpenCV-stabilize, animate editorial HUD & subtitles, apply Ken Burns drift
    and gentle warm film transition effects, and encode a single Vlog shot segment to `out_mp4`.
    """
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)) or ".", exist_ok=True)
    target_dur = float(target_dur)
    speed_factor = float(speed_factor)
    if not math.isfinite(target_dur) or target_dur <= 0:
        raise ValueError(f"target_dur must be positive and finite, got {target_dur!r}")
    if not math.isfinite(speed_factor) or speed_factor <= 0:
        raise ValueError(f"speed_factor must be positive and finite, got {speed_factor!r}")
    target_frames = max(1, int(round(target_dur * fps)))
    raw_fetch_dur = target_dur * speed_factor + 0.3

    speed_prefix = f"setpts=PTS/{speed_factor:.8g}," if abs(speed_factor - 1.0) > 1e-6 else ""
    if (bg_fill or "blur").lower() == "blur":
        vf_chain = (
            f"{speed_prefix}split[bg][fg];"
            f"[bg]scale=160:160:force_original_aspect_ratio=increase,crop=160:160,"
            f"gblur=sigma=9,scale={width}:{height},eq=brightness=-0.15:saturation=0.92[bgb];"
            f"[fg]scale={width}:{height}:force_original_aspect_ratio=decrease[fgs];"
            f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2"
        )
    else:
        vf_chain = (
            f"{speed_prefix}scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2"
        )

    cmd_dec = [
        "ffmpeg", "-v", "quiet",
        "-ss", str(start_sec), "-t", str(raw_fetch_dur),
        "-i", video_path,
        "-vf", vf_chain,
        "-r", str(fps),
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-",
    ]
    proc = subprocess.Popen(cmd_dec, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    frame_bytes = width * height * 3
    frame_store_path = out_mp4 + ".frames.tmp"
    frame_store = np.memmap(
        frame_store_path,
        dtype=np.uint8,
        mode="w+",
        shape=(target_frames, height, width, 3),
    )
    decoded_frames = 0
    while proc.stdout is not None and decoded_frames < target_frames:
        buf = proc.stdout.read(frame_bytes)
        if len(buf) < frame_bytes:
            break
        frame_store[decoded_frames] = np.frombuffer(buf, dtype=np.uint8).reshape((height, width, 3))
        decoded_frames += 1
    if proc.stdout is not None:
        proc.stdout.close()
    proc.wait()

    if decoded_frames == 0:
        del frame_store
        if os.path.exists(frame_store_path):
            os.remove(frame_store_path)
        return False
    while decoded_frames < target_frames:
        frame_store[decoded_frames] = frame_store[decoded_frames - 1]
        decoded_frames += 1
    frame_store.flush()

    frames = frame_store
    n_frames = target_frames
    diff = (
        compute_stabilization_corrections(frames)
        if (stabilize and n_frames > 5)
        else np.zeros((max(1, n_frames - 1), 3), dtype=np.float32)
    )

    top_rgba, sub_rgba, chap_rgba = render_cinematic_hud_layers(
        width, height, tag_text, sub_text,
        en_sub_text=en_sub_text, chapter_info=chapter_info, geo_prefix=geo_prefix,
    )
    top_band = _alpha_y_band(top_rgba, pad=36)
    sub_band = _alpha_y_band(sub_rgba, pad=36)
    chap_band = _alpha_y_band(chap_rgba, pad=42)

    temp_video_only = out_mp4 + ".vid.mp4"
    cmd_enc = [
        "ffmpeg", "-y", "-v", "quiet",
        "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{width}x{height}", "-r", str(fps),
        "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-x264-params", "bframes=0",
        "-pix_fmt", "yuv420p",
        temp_video_only,
    ]
    enc_proc = subprocess.Popen(cmd_enc, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    is_portrait = height > width
    use_bars = (not is_portrait) if letterbox is None else bool(letterbox)
    bar_h = max(0, int(round(height * 36 / 1080.0))) if use_bars else 0
    base_zoom = 1.042 if stabilize else 1.0
    drift_mode = (drift or "none").lower().strip()
    warm_glow_bgr = np.array([215.0, 238.0, 255.0], dtype=np.float32).reshape((1, 1, 3))

    for i in range(n_frames):
        frame = frames[i]
        progress = i / float(max(1, n_frames - 1))
        drift_boost = 0.0
        if drift_mode in ("in", "push"):
            drift_boost = 0.032 * progress
        elif drift_mode in ("out", "pull"):
            drift_boost = 0.032 * (1.0 - progress)

        punch_boost = (0.048 * ((6 - i) / 6.0) ** 2 if (punch_in and i < 6) else 0.0) + drift_boost
        if i < n_frames - 1:
            dx_raw, dy_raw, da_raw = float(diff[i][0]), float(diff[i][1]), float(diff[i][2])
        else:
            dx_raw, dy_raw, da_raw = 0.0, 0.0, 0.0

        if stabilize or punch_boost > 0:
            stab_frame = warp_stabilized_frame(
                frame, dx_raw, dy_raw, da_raw, base_zoom=base_zoom, punch_boost=punch_boost
            )
        else:
            stab_frame = frame.copy()

        stab_frame = apply_cinematic_bars_and_scrim(stab_frame, bar_h=bar_h)

        p_in = ease_out_cubic(min(1.0, (i + 1) / 11.0))
        p_out = ease_out_cubic(min(1.0, (n_frames - i) / 8.0))
        hud_op = min(p_in, p_out)
        hud_dx = int(round((1.0 - p_in) * -24))
        sub_dy = int(round((1.0 - p_in) * 16))

        if top_band[1] > top_band[0]:
            stab_frame = composite_animated_layer(stab_frame, top_rgba, top_band, opacity=hud_op, dx=hud_dx, dy=0)
        if sub_band[1] > sub_band[0]:
            stab_frame = composite_animated_layer(stab_frame, sub_rgba, sub_band, opacity=hud_op, dx=0, dy=sub_dy)

        if chap_rgba is not None and i < 72 and chap_band[1] > chap_band[0]:
            cp_in = ease_out_cubic(min(1.0, (i + 1) / 14.0))
            cp_out = ease_out_cubic(min(1.0, (72 - i) / 14.0))
            c_op = min(cp_in, cp_out)
            c_dy = int(round((1.0 - cp_in) * 22))
            stab_frame = composite_animated_layer(
                stab_frame, chap_rgba, chap_band, opacity=c_op, dx=0, dy=c_dy
            )

        if white_flash and i < 4:
            # Soft warm film-burn flash rather than harsh blinding pure white
            flash_alpha = 0.34 * ((4 - i) / 4.0) ** 1.5
            stab_frame = (
                stab_frame.astype(np.float32) * (1.0 - flash_alpha) + warm_glow_bgr * flash_alpha
            ).astype(np.uint8)

        if enc_proc.stdin is not None:
            enc_proc.stdin.write(stab_frame.tobytes())

    if enc_proc.stdin is not None:
        enc_proc.stdin.close()
    enc_proc.wait()

    if ambient_vol is None:
        vol_val = 0.0 if "HIGHLIGHT" in tag_text.upper() else 0.22
    else:
        vol_val = ambient_vol

    # Check if input video has an audio stream; if not, generate silent stereo track so concat always succeeds
    probe_audio = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "a",
            "-show_entries", "stream=index", "-of", "csv=p=0", video_path,
        ],
        capture_output=True,
        text=True,
    )
    if probe_audio.returncode != 0:
        raise RuntimeError(
            f"Could not inspect audio streams in {video_path}: "
            f"{probe_audio.stderr.strip() or 'ffprobe exited with a non-zero status'}"
        )
    has_audio = bool(probe_audio.stdout.strip())

    if has_audio:
        cmd_mux = [
            "ffmpeg", "-y", "-v", "quiet",
            "-i", temp_video_only,
            "-ss", str(start_sec), "-t", str(raw_fetch_dur),
            "-i", video_path,
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy",
            "-af", f"{_atempo_chain(speed_factor)},volume={vol_val:.2f},afade=t=in:st=0:d=0.10,afade=t=out:st={max(0.05, target_dur-0.12):.2f}:d=0.10,apad",
            "-ar", "44100", "-ac", "2", "-c:a", "aac", "-b:a", "192k",
            "-t", f"{target_dur:.4f}",
            out_mp4,
        ]
    else:
        cmd_mux = [
            "ffmpeg", "-y", "-v", "quiet",
            "-i", temp_video_only,
            "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-t", f"{target_dur:.4f}",
            out_mp4,
        ]

    subprocess.run(cmd_mux, check=True)
    if os.path.exists(temp_video_only):
        os.remove(temp_video_only)
    del frame_store
    if os.path.exists(frame_store_path):
        os.remove(frame_store_path)
    return True
