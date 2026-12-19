"""
Editorial Magazine & Triptych Collage Cover Generators for 16:9 Landscape & 9:16 Portrait Vlog Thumbnails.
Supports automatic title font scaling, multi-line subtitle wrapping, and travel vibe color toning.
"""

import os
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from .fonts import load_editorial_font
from .typography import (
    draw_tracked_text,
    measure_tracked_text,
    resolve_aspect_dimensions,
    wrap_tracked_lines,
)


def _apply_cover_vibe(img: Image.Image, vibe: str = "cinema") -> Image.Image:
    """Apply subtle travel vibe color toning to cover photography."""
    v = (vibe or "cinema").lower().strip()
    if v == "clean":
        return ImageEnhance.Contrast(ImageEnhance.Color(img).enhance(1.05)).enhance(1.03)
    if v == "film":
        enh = ImageEnhance.Contrast(ImageEnhance.Color(img).enhance(1.12)).enhance(1.05)
        arr = np.array(enh, dtype=np.float32)
        arr[:, :, 0] = np.clip(arr[:, :, 0] * 1.05 + 6.0, 0, 255)
        arr[:, :, 1] = np.clip(arr[:, :, 1] * 1.02 + 3.0, 0, 255)
        arr[:, :, 2] = np.clip(arr[:, :, 2] * 0.95 + 2.0, 0, 255)
        return Image.fromarray(arr.astype(np.uint8))
    if v == "summer":
        enh = ImageEnhance.Brightness(ImageEnhance.Color(img).enhance(1.22)).enhance(1.04)
        arr = np.array(enh, dtype=np.float32)
        arr[:, :, 1] = np.clip(arr[:, :, 1] * 1.02, 0, 255)
        arr[:, :, 2] = np.clip(arr[:, :, 2] * 1.05, 0, 255)
        return Image.fromarray(arr.astype(np.uint8))
    if v == "sunset":
        enh = ImageEnhance.Contrast(ImageEnhance.Color(img).enhance(1.20)).enhance(1.07)
        arr = np.array(enh, dtype=np.float32)
        arr[:, :, 0] = np.clip(arr[:, :, 0] * 1.08 + 5.0, 0, 255)
        arr[:, :, 1] = np.clip(arr[:, :, 1] * 1.01, 0, 255)
        arr[:, :, 2] = np.clip(arr[:, :, 2] * 0.92, 0, 255)
        return Image.fromarray(arr.astype(np.uint8))
    # Default cinema
    return ImageEnhance.Contrast(ImageEnhance.Color(img).enhance(1.16)).enhance(1.07)


def _cover_crop(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """Center-crop and resize any PIL image to fill (target_w, target_h) without distortion."""
    src_w, src_h = img.size
    if src_w <= 0 or src_h <= 0:
        return img.resize((target_w, target_h))
    scale = max(target_w / float(src_w), target_h / float(src_h))
    new_w = max(target_w, int(round(src_w * scale)))
    new_h = max(target_h, int(round(src_h * scale)))
    resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.BICUBIC)
    left = max(0, (new_w - target_w) // 2)
    top = max(0, (new_h - target_h) // 2)
    return resized.crop((left, top, left + target_w, top + target_h))


def extract_hd_frame(
    video_path: str,
    sec: float,
    out_jpg: str,
    aspect: str = "16:9",
) -> Image.Image:
    """Extract a high-quality frame matching `aspect` (1920x1080 or 1080x1920) from `video_path` at `sec`."""
    os.makedirs(os.path.dirname(os.path.abspath(out_jpg)) or ".", exist_ok=True)
    w, h = resolve_aspect_dimensions(aspect=aspect)
    cmd = [
        "ffmpeg", "-y", "-v", "quiet",
        "-ss", str(max(0.0, float(sec))), "-i", video_path,
        "-frames:v", "1",
        "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}",
        "-q:v", "2", out_jpg,
    ]
    subprocess.run(cmd, check=True)
    return Image.open(out_jpg).convert("RGB")


def build_magazine_cover(
    bg_img: Image.Image,
    out_path: str,
    header_str: str = "CINEVLOG TRAVELOGUE   //   4K CINEMATIC EDITION",
    badge_str: str = "EPISODE 01 · 4K",
    main_title: str = "山海漫游记",
    sub_hook: str = "电影级自动防抖与音画同步剪辑",
    en_hook: str = "AI-Driven Cinematic Travelogue & Editorial Typography",
    aspect: str = "16:9",
    vibe: str = "cinema",
) -> str:
    """
    Style A: Editorial Magazine Cover (16:9 Landscape or 9:16 Portrait) with top decorative rules,
    amber badge, auto-fitted tracked bold serif headline, and wrapped bilingual hooks.
    """
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    w, h = resolve_aspect_dimensions(aspect=aspect)
    is_portrait = h > w

    img = _apply_cover_vibe(_cover_crop(bg_img, w, h), vibe=vibe)
    rgba = img.convert("RGBA")

    scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(scrim)
    top_h = 280 if is_portrait else 250
    bot_h = 680 if is_portrait else 470
    for y in range(top_h):
        alpha = int(165 * (1.0 - y / float(top_h)) ** 1.6)
        sdraw.line([(0, y), (w, y)], fill=(10, 15, 28, alpha))
    for y in range(h - bot_h, h):
        p = (y - (h - bot_h)) / float(bot_h)
        alpha = int(230 * (p ** 1.35))
        sdraw.line([(0, y), (w, y)], fill=(8, 12, 22, alpha))
    rgba = Image.alpha_composite(rgba, scrim)

    txt_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sh_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    tdraw = ImageDraw.Draw(txt_layer)
    shdraw = ImageDraw.Draw(sh_layer)

    top_header = "CINEVLOG   //   TRAVEL DIARY" if (is_portrait and len(header_str) > 32) else header_str
    font_top = load_editorial_font("meta", 24 if is_portrait else 26)
    font_sub_cn = load_editorial_font("sans", 40 if is_portrait else 44, variation="Bold")
    font_sub_en = load_editorial_font("italic", 28 if is_portrait else 33)
    font_badge = load_editorial_font("meta", 26 if is_portrait else 28)

    top_track = 4 if is_portrait else 6
    tw, _ = measure_tracked_text(tdraw, top_header, font_top, tracking=top_track)
    margin_x = 68 if is_portrait else 92
    tx = max(margin_x, (w - tw) // 2)
    top_y = 76 if is_portrait else 52
    if tx > margin_x + 40:
        tdraw.line([(margin_x, top_y + 14), (tx - 24, top_y + 14)], fill=(253, 230, 138, 210), width=2)
        tdraw.line([(tx + tw + 24, top_y + 14), (w - margin_x, top_y + 14)], fill=(253, 230, 138, 210), width=2)
    draw_tracked_text(tdraw, tx, top_y, top_header, font_top, fill=(253, 230, 138, 245), tracking=top_track)

    max_content_w = w - margin_x * 2
    big_px = 108 if is_portrait else 124
    big_track = 14 if is_portrait else 22
    font_big = load_editorial_font("serif", big_px, variation="Black")
    while big_px > 54 and measure_tracked_text(tdraw, main_title, font_big, tracking=big_track)[0] > max_content_w:
        big_px -= 6
        big_track = max(4, big_track - 2)
        font_big = load_editorial_font("serif", big_px, variation="Black")

    _, mh = measure_tracked_text(tdraw, main_title, font_big, tracking=big_track)
    sub_lines = wrap_tracked_lines(tdraw, sub_hook, font_sub_cn, max_content_w, tracking=3, max_lines=2)
    en_lines = wrap_tracked_lines(tdraw, en_hook, font_sub_en, max_content_w, tracking=1, max_lines=2)

    sub_block_h = len(sub_lines) * (48 if is_portrait else 52)
    en_block_h = len(en_lines) * (34 if is_portrait else 38)
    bottom_pad = 135 if is_portrait else 88
    my = h - bottom_pad - en_block_h - sub_block_h - mh - 48

    bw, _ = measure_tracked_text(tdraw, badge_str, font_badge, tracking=3)
    tdraw.rounded_rectangle([margin_x, my - 60, margin_x + bw + 42, my - 14], radius=8, fill=(245, 158, 11, 245))
    draw_tracked_text(tdraw, margin_x + 21, my - 52, badge_str, font_badge, fill=(15, 23, 42, 255), tracking=3)

    draw_tracked_text(
        shdraw, margin_x + 4, my + 6, main_title, font_big,
        fill=(0, 0, 0, 240), tracking=big_track, stroke_width=10, stroke_fill=(0, 0, 0, 220),
    )
    draw_tracked_text(tdraw, margin_x, my, main_title, font_big, fill=(255, 255, 255, 255), tracking=big_track)

    cur_y = my + mh + 28
    for sline in sub_lines:
        draw_tracked_text(
            shdraw, margin_x + 3, cur_y + 4, sline, font_sub_cn,
            fill=(0, 0, 0, 235), tracking=3, stroke_width=6, stroke_fill=(0, 0, 0, 220),
        )
        draw_tracked_text(tdraw, margin_x, cur_y, sline, font_sub_cn, fill=(253, 230, 138, 255), tracking=3)
        cur_y += 48 if is_portrait else 52

    cur_y += 8
    for eline in en_lines:
        draw_tracked_text(shdraw, margin_x + 2, cur_y + 2, eline, font_sub_en, fill=(0, 0, 0, 220), tracking=1)
        draw_tracked_text(tdraw, margin_x, cur_y, eline, font_sub_en, fill=(226, 232, 240, 240), tracking=1)
        cur_y += 34 if is_portrait else 38

    sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(radius=10))
    rgba = Image.alpha_composite(rgba, sh_layer)
    rgba = Image.alpha_composite(rgba, txt_layer)
    rgba.convert("RGB").save(out_path, quality=95)
    return out_path


def build_triptych_cover(
    img_left: Image.Image,
    img_top_right: Image.Image,
    img_bot_right: Image.Image,
    out_path: str,
    badge_str: str = "TRAVEL VLOG // 4K",
    main_title: str = "城市漫游指南",
    sub_hook: str = "地标建筑 · 街头烟火 · 地道风味",
    en_hook: str = "Highlights, Landmarks & Local Flavors · 4K Travelogue",
    aspect: str = "16:9",
    vibe: str = "cinema",
) -> str:
    """
    Style B: Three-Panel Triptych Collage Cover (16:9 Landscape or 9:16 Portrait).
    """
    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    w, h = resolve_aspect_dimensions(aspect=aspect)
    is_portrait = h > w
    canvas = Image.new("RGB", (w, h), (10, 15, 25))

    if is_portrait:
        # 9:16 Xiaohongshu Collage: Top hero (1080x1140) + Bottom two side-by-side panels
        hero_h = int(h * 0.595)
        sub_h = h - hero_h - 8
        half_w = (w - 8) // 2
        canvas.paste(_apply_cover_vibe(_cover_crop(img_left, w, hero_h), vibe=vibe), (0, 0))
        canvas.paste(_apply_cover_vibe(_cover_crop(img_top_right, half_w, sub_h), vibe=vibe), (0, hero_h + 8))
        canvas.paste(_apply_cover_vibe(_cover_crop(img_bot_right, w - half_w - 8, sub_h), vibe=vibe), (half_w + 8, hero_h + 8))

        rgba = canvas.convert("RGBA")
        draw_grid = ImageDraw.Draw(rgba)
        draw_grid.rectangle([0, hero_h, w, hero_h + 8], fill=(255, 255, 255, 255))
        draw_grid.rectangle([half_w, hero_h + 8, half_w + 8, h], fill=(255, 255, 255, 255))

        scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(scrim)
        for y in range(hero_h - 460, hero_h):
            p = (y - (hero_h - 460)) / 460.0
            alpha = int(235 * (p ** 1.3))
            sdraw.line([(0, y), (w, y)], fill=(8, 12, 22, alpha))
        rgba = Image.alpha_composite(rgba, scrim)
        text_max_w = w - 128
        mx, anchor_bottom = 64, hero_h - 42
    else:
        left_w = int(w * 0.583)
        right_w = w - left_w - 8
        top_h = (h - 8) // 2
        bot_h = h - top_h - 8
        canvas.paste(_apply_cover_vibe(_cover_crop(img_left, left_w, h), vibe=vibe), (0, 0))
        canvas.paste(_apply_cover_vibe(_cover_crop(img_top_right, right_w, top_h), vibe=vibe), (left_w + 8, 0))
        canvas.paste(_apply_cover_vibe(_cover_crop(img_bot_right, right_w, bot_h), vibe=vibe), (left_w + 8, top_h + 8))

        rgba = canvas.convert("RGBA")
        draw_grid = ImageDraw.Draw(rgba)
        draw_grid.rectangle([left_w, 0, left_w + 8, h], fill=(255, 255, 255, 255))
        draw_grid.rectangle([left_w + 8, top_h, w, top_h + 8], fill=(255, 255, 255, 255))

        scrim = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(scrim)
        for y in range(h - 520, h):
            p = (y - (h - 520)) / 520.0
            alpha = int(235 * (p ** 1.3))
            sdraw.line([(0, y), (left_w, y)], fill=(8, 12, 22, alpha))
        rgba = Image.alpha_composite(rgba, scrim)
        text_max_w = left_w - 136
        mx, anchor_bottom = 72, h - 72

    txt_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sh_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    tdraw = ImageDraw.Draw(txt_layer)
    shdraw = ImageDraw.Draw(sh_layer)

    font_tag = load_editorial_font("meta", 25 if is_portrait else 28)
    font_sub = load_editorial_font("sans", 34 if is_portrait else 38, variation="Bold")
    font_en = load_editorial_font("italic", 25 if is_portrait else 29)

    big_px = 96 if is_portrait else 112
    big_track = 12 if is_portrait else 18
    font_big = load_editorial_font("serif", big_px, variation="Black")
    while big_px > 48 and measure_tracked_text(tdraw, main_title, font_big, tracking=big_track)[0] > text_max_w:
        big_px -= 6
        big_track = max(4, big_track - 2)
        font_big = load_editorial_font("serif", big_px, variation="Black")

    _, mh = measure_tracked_text(tdraw, main_title, font_big, tracking=big_track)
    sub_lines = wrap_tracked_lines(tdraw, sub_hook, font_sub, text_max_w, tracking=2, max_lines=2)
    en_lines = wrap_tracked_lines(tdraw, en_hook, font_en, text_max_w, tracking=1, max_lines=2)

    sub_h_block = len(sub_lines) * (42 if is_portrait else 46)
    en_h_block = len(en_lines) * (30 if is_portrait else 34)
    my = anchor_bottom - en_h_block - sub_h_block - mh - 36

    bw, _ = measure_tracked_text(tdraw, badge_str, font_tag, tracking=3)
    tdraw.rounded_rectangle([mx, my - 56, mx + bw + 40, my - 10], radius=8, fill=(245, 158, 11, 250))
    draw_tracked_text(tdraw, mx + 20, my - 48, badge_str, font_tag, fill=(10, 15, 28, 255), tracking=3)

    draw_tracked_text(
        shdraw, mx + 4, my + 6, main_title, font_big,
        fill=(0, 0, 0, 245), tracking=big_track, stroke_width=10, stroke_fill=(0, 0, 0, 225),
    )
    draw_tracked_text(tdraw, mx, my, main_title, font_big, fill=(255, 255, 255, 255), tracking=big_track)

    cur_y = my + mh + 22
    for sline in sub_lines:
        draw_tracked_text(
            shdraw, mx + 3, cur_y + 4, sline, font_sub,
            fill=(0, 0, 0, 240), tracking=2, stroke_width=5, stroke_fill=(0, 0, 0, 220),
        )
        draw_tracked_text(tdraw, mx, cur_y, sline, font_sub, fill=(253, 230, 138, 255), tracking=2)
        cur_y += 42 if is_portrait else 46

    cur_y += 6
    for eline in en_lines:
        draw_tracked_text(shdraw, mx + 2, cur_y + 2, eline, font_en, fill=(0, 0, 0, 220), tracking=1)
        draw_tracked_text(tdraw, mx, cur_y, eline, font_en, fill=(226, 232, 240, 240), tracking=1)
        cur_y += 30 if is_portrait else 34

    sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(radius=9))
    rgba = Image.alpha_composite(rgba, sh_layer)
    rgba = Image.alpha_composite(rgba, txt_layer)
    rgba.convert("RGB").save(out_path, quality=95)
    return out_path
