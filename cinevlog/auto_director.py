"""
Smart Travel Vlog Auto-Director (`cinevlog auto` & Web Studio One-Click Render).
Turns raw or lightly annotated travel MP4/MOV clips into an atmospheric, well-paced Cinematic Vlog:
1. Supports single-day (`--day 1`) OR full-trip compilation (`--day all`)
2. Honors Web Studio user trims (`inPoint`/`outPoint`), starred highlights (`star`), live audio (`keepAudio`), and notes (`userDesc`)
3. Runs OpenCV optical-flow, sharpness & colorfulness scoring + splits ultra-long takes when clip count is low
4. Dynamic musical wave pacing (establishing opener, rhythmic variation, lingering finale) + gentle Ken Burns drift
5. Time-of-day poetic chapters (Morning / Afternoon / Golden Hour / Nightfall) & optional global LLM friend-chat polish
"""

from datetime import datetime
import json
import os
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from .covers import build_magazine_cover, build_triptych_cover, extract_hd_frame
from .cv_engine import fmt_mmss, parse_time_str, select_best_subwindows
from .models.asr import transcribe_media
from .models.music import infer_style_bpm
from .models.vision import analyze_video_frames_vlm, polish_travel_story_llm
from .pipeline import render_edl_project, snap_to_beat
from .scanner import scan_footage_directory


def _parse_shot_datetime(shot_time_str: str) -> Optional[datetime]:
    try:
        return datetime.strptime((shot_time_str or "").strip(), "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None


def _time_of_day_chapter(shot_time_str: str) -> Tuple[str, str, str, str]:
    """Classify shooting timestamp into a natural travel time-of-day chapter."""
    dt = _parse_shot_datetime(shot_time_str)
    hour = dt.hour + (dt.minute / 60.0) if dt else 10.0
    if 5.0 <= hour < 11.0:
        return ("morning", "晨光漫步", "Morning Light & Departure", "MORNING")
    if 11.0 <= hour < 16.5:
        return ("afternoon", "午后街巷", "Afternoon Wanderings", "AFTERNOON")
    if 16.5 <= hour < 19.3:
        return ("sunset", "橘金落日", "Golden Hour Glow", "GOLDEN HOUR")
    return ("night", "夜色烟火", "City Lights & Night Vibes", "NIGHTFALL")


def _poetic_en_fallback(shot_time_str: str, mood: str = "") -> str:
    """Return a clean, atmospheric English travel caption instead of raw debug strings."""
    dt = _parse_shot_datetime(shot_time_str)
    clock = dt.strftime("%I:%M %p") if dt else ""
    bucket, _, _, _ = _time_of_day_chapter(shot_time_str)
    phrases = {
        "morning": "Soft morning light along the journey",
        "afternoon": "Wandering through sunlit streets & local corners",
        "sunset": "Golden hour warmth fading into the horizon",
        "night": "Evening glow and vibrant local night vibes",
    }
    base = phrases.get(bucket, "Fleeting moments captured on the road")
    return f"{base} · {clock}" if clock else base


def _format_clock_tag(shot_time_str: str, label: str) -> str:
    """Convert '2026-10-30 08:35:12' + label into '08:35 AM · <label>'."""
    dt = _parse_shot_datetime(shot_time_str)
    if dt:
        return f"{dt.strftime('%I:%M %p')} · {label}"
    return label


def _detect_dominant_aspect(clips: List[Dict[str, Any]]) -> str:
    """Auto-detect whether most clips in the batch are 9:16 portrait or 16:9 landscape."""
    import subprocess
    portrait_votes = 0
    landscape_votes = 0
    for c in clips[:9]:
        w = c.get("width")
        h = c.get("height")
        if not (w and h):
            src = c.get("sourceFile", "")
            if src and os.path.isfile(src):
                try:
                    out = subprocess.check_output(
                        [
                            "ffprobe", "-v", "error", "-select_streams", "v:0",
                            "-show_entries", "stream=width,height:stream_side_data=rotation",
                            "-of", "json", src,
                        ],
                        stderr=subprocess.DEVNULL,
                    ).decode("utf-8", errors="replace")
                    info = json.loads(out).get("streams", [{}])[0]
                    w, h = int(info.get("width", 1920)), int(info.get("height", 1080))
                    for sd in info.get("side_data_list", []):
                        rot = abs(int(float(sd.get("rotation", 0))))
                        if rot in (90, 270):
                            w, h = h, w
                except Exception:
                    w, h = 1920, 1080
        if w and h:
            if int(h) > int(w):
                portrait_votes += 1
            else:
                landscape_votes += 1
    return "9:16" if portrait_votes > landscape_votes else "16:9"


def _is_all_days_selector(day: Union[int, str, None]) -> bool:
    if day is None:
        return True
    if isinstance(day, str):
        return day.strip().lower() in ("all", "0", "*", "trip")
    return int(day) <= 0


def build_zero_annotation_edl(
    roadmap: Dict[str, Any],
    day: Union[int, str, None] = 1,
    mode: str = "auto",
    bpm: Optional[float] = None,
    bgm_style: str = "tropical_120bpm",
    shot_dur: float = 3.0,
    enable_vo: bool = True,
    geo_prefix: str = "CINEVLOG 4K",
    episode_title: str = "光影漫游记",
    vibe: str = "film",
    aspect: str = "16:9",
) -> Dict[str, Any]:
    """
    Build a complete `edl.json` from unannotated or Studio-curated clips in `roadmap`.
    Supports single day (`day=1`) or full multi-day trip compilation (`day="all"` or `day=0`).
    """
    days = roadmap.get("days", [])
    if not days:
        raise ValueError("No video clips found in roadmap.")

    all_days_mode = _is_all_days_selector(day)
    selected_entries: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    day_summary_parts: List[str] = []

    if all_days_mode:
        for d_obj in days:
            if d_obj.get("summary") and "请为下方实拍片段" not in str(d_obj.get("summary")):
                day_summary_parts.append(f"Day {d_obj.get('day')}: {d_obj.get('summary')}")
            for c in d_obj.get("clips", []):
                if c.get("keep", True):
                    selected_entries.append((d_obj, c))
        if not selected_entries:
            raise ValueError("No active clips found across any day in the roadmap.")
        primary_day_num = 1
    else:
        day_int = int(day)  # type: ignore
        day_obj = next((d for d in days if d.get("day") == day_int), None)
        if day_obj is None:
            raise ValueError(f"Day {day_int} was not found in the roadmap.")
        if day_obj.get("summary") and "请为下方实拍片段" not in str(day_obj.get("summary")):
            day_summary_parts.append(str(day_obj.get("summary")))
        for c in day_obj.get("clips", []):
            if c.get("keep", True):
                selected_entries.append((day_obj, c))
        if not selected_entries:
            raise ValueError(f"Day {day_int} has no active clips.")
        primary_day_num = day_int

    effective_aspect = (
        _detect_dominant_aspect([c for _, c in selected_entries])
        if (aspect or "").lower().strip() == "auto"
        else (aspect or "16:9")
    )
    style_bpm = infer_style_bpm(bgm_style)
    effective_bpm = style_bpm if bpm is None else float(bpm)
    beat_unit = 60.0 / effective_bpm
    beat_shot_dur = snap_to_beat(shot_dur, bpm=effective_bpm, min_sec=1.5)
    analyzed_items: List[Dict[str, Any]] = []

    use_vlm = mode in ("auto", "ai")
    total_raw_clips = len(selected_entries)

    for idx, (d_obj, clip) in enumerate(selected_entries, start=1):
        src = clip["sourceFile"]
        full_dur = max(1.0, float(clip.get("duration", beat_shot_dur)))

        # Honor Web Studio manual In/Out trim points!
        t_in = max(0.0, parse_time_str(clip.get("inPoint", "00:00")))
        raw_out = parse_time_str(clip.get("outPoint", "")) if clip.get("outPoint") else full_dur
        t_out = min(full_dur, raw_out if raw_out > t_in + 0.4 else full_dur)
        if t_out <= t_in + 0.3:
            t_in, t_out = 0.0, full_dur
        trim_span = t_out - t_in
        user_trimmed = (t_in > 0.2) or (t_out < full_dur - 0.8)

        # Extract 2 best moments from long takes (>12s) when the user has few clips (<=4)
        num_sub = 1
        if total_raw_clips <= 4 and not user_trimmed and trim_span >= max(12.0, beat_shot_dur * 3.5):
            num_sub = 2

        if user_trimmed and trim_span <= beat_shot_dur * 1.65:
            segs = [{"start": round(t_in, 1), "end": round(t_out, 1), "score": 125.0}]
        else:
            segs = select_best_subwindows(
                src, t_in, t_out, target_dur=beat_shot_dur, num_segments=num_sub
            )

        desc_cn = (clip.get("userDesc") or "").strip()
        loc_tag = ""
        en_line = ""
        shot_type = ""
        mood = ""

        # Zero-annotation VLM visual understanding (cloud VLM or local Ollama Qwen2.5-VL)
        if not desc_cn and use_vlm:
            try:
                vlm_res = analyze_video_frames_vlm(src, full_dur)
                if vlm_res:
                    mid = vlm_res[len(vlm_res) // 2]
                    desc_cn = str(mid.get("description", "")).strip()
                    loc_tag = str(mid.get("location_tag", "")).strip()
                    en_line = str(mid.get("en", "")).strip()
                    shot_type = str(mid.get("shot_type", "")).strip()
                    mood = str(mid.get("mood", "")).strip()
            except Exception as exc:
                if mode == "ai":
                    raise
                if idx == 1:
                    print(f"[Auto-Director] VLM unavailable ({exc}); switching to offline CV Travel mode.")
                use_vlm = False

        # Optional ASR speech snippet fallback
        asr_line = ""
        if not desc_cn and mode in ("auto", "ai"):
            try:
                asr_segs = transcribe_media(src)
                if asr_segs:
                    asr_line = asr_segs[0].get("text", "").strip()
            except Exception as exc:
                if idx == 1:
                    print(f"[Auto-Director] ASR unavailable ({exc}); continuing without transcript.")

        is_starred = bool(clip.get("star", False))
        keep_audio = bool(clip.get("keepAudio", clip.get("keep_audio", False)))

        for sub_i, seg in enumerate(segs):
            score_boost = 150.0 if is_starred else 0.0
            analyzed_items.append({
                "idx": len(analyzed_items) + 1,
                "day_num": int(d_obj.get("day", 1)),
                "day_date": str(d_obj.get("date", "")),
                "day_title": str(d_obj.get("title", "")),
                "clip": clip,
                "start": seg["start"],
                "avail_dur": max(1.0, float(seg["end"]) - float(seg["start"])),
                "user_trimmed": user_trimmed,
                "score": float(seg["score"]) + score_boost,
                "star": is_starred,
                "keep_audio": keep_audio,
                "desc_cn": (desc_cn or asr_line) if sub_i == 0 else "",
                "loc_tag": loc_tag,
                "en_line": en_line if sub_i == 0 else "",
                "shot_type": shot_type,
                "mood": mood,
            })

    # Optional global LLM storyteller pass when descriptions exist and AI mode is allowed
    story_polish: Optional[Dict[str, Any]] = None
    has_any_semantics = any(bool(x["desc_cn"]) for x in analyzed_items)
    if has_any_semantics and mode in ("auto", "ai") and (
        use_vlm or os.environ.get("OPENAI_API_KEY") or os.environ.get("VISION_API_KEY")
    ):
        digest = [
            {
                "order": it["idx"],
                "day": it["day_num"],
                "time": it["clip"].get("shotTime", ""),
                "note": it["desc_cn"],
                "mood": it["mood"] or it["shot_type"],
            }
            for it in analyzed_items
        ]
        story_polish = polish_travel_story_llm(
            clips_digest=digest,
            episode_title=episode_title,
            day_summary=" | ".join(day_summary_parts),
        )

    vo_blocks: List[Dict[str, Any]] = []
    shots: List[Dict[str, Any]] = []

    # 1. Cold-Open Fast Highlight Montage if we have >= 5 shots
    if len(analyzed_items) >= 5:
        n_hi = 4 if len(analyzed_items) >= 6 else 3
        top_highlights = sorted(analyzed_items, key=lambda x: x["score"], reverse=True)[:n_hi]
        top_highlights.sort(key=lambda x: x["idx"])
        hi_dur = snap_to_beat(max(1.0, beat_unit * 2.0), bpm=effective_bpm, min_sec=0.9)
        sub_label = "FULL TRIP HIGHLIGHTS" if all_days_mode else f"DAY {primary_day_num:02d} // HIGHLIGHTS"
        for h_i, h_item in enumerate(top_highlights):
            c = h_item["clip"]
            shots.append({
                "cid": c["id"],
                "video": c["sourceFile"],
                "start": h_item["start"],
                "dur": hi_dur,
                "tag": f"HIGHLIGHT · 掠影 {h_i + 1:02d}",
                "sub": h_item["desc_cn"][:24] if h_item["desc_cn"] else f"{episode_title} · 旅途高光时刻",
                "en": h_item["en_line"] or "TRAVEL HIGHLIGHTS · CINEMATIC MOMENTS",
                "chap": (
                    [episode_title, "Travel Memories & Highlights", sub_label]
                    if h_i == 0
                    else None
                ),
                "flash": (h_i == 0),
                "punch": True,
                "drift": "in" if h_i % 2 == 0 else "out",
                "speed": 1.0,
            })

    # 2. Main Chronological Story Timeline with Dynamic Musical Wave Pacing & Time-of-Day Chapters
    polished_shots = story_polish.get("shots", []) if story_polish else []
    emitted_vo_groups: set[str] = set()
    last_day_seen: Optional[int] = None
    last_tod_bucket: Optional[str] = None
    shots_since_chap = 99
    act_counter = 1
    n_main = len(analyzed_items)

    # Musical wave offsets (in beats) for natural breathing rhythm instead of flat robotic 3.0s cuts
    wave_beats = [1, 0, -1, 0, 1, 0, -1, 1]

    for pos, item in enumerate(analyzed_items):
        c = item["clip"]
        shot_time = c.get("shotTime", "")
        p_info = polished_shots[pos] if pos < len(polished_shots) else {}

        desc = str(p_info.get("sub") or item["desc_cn"] or "").strip()
        en_sub = str(p_info.get("en") or item["en_line"] or "").strip()
        if desc and not en_sub:
            en_sub = _poetic_en_fallback(shot_time, item["mood"])

        tod_bucket, tod_cn, tod_en, tod_badge = _time_of_day_chapter(shot_time)
        short_loc = (
            str(p_info.get("tag") or "").strip()
            or item["loc_tag"]
            or item["mood"]
            or item["shot_type"]
            or tod_cn
        )[:12]
        tag = _format_clock_tag(shot_time, short_loc)

        # Smart chapter card insertion: Day transitions (in all-days mode) or Time-of-Day transitions
        chap = None
        if all_days_mode and item["day_num"] != last_day_seen:
            d_num = item["day_num"]
            raw_d_title = item["day_title"]
            clean_title = (
                raw_d_title.replace("素材库", "").strip()
                if (raw_d_title and "素材库" not in raw_d_title)
                else f"Day {d_num} · {tod_cn}"
            )
            chap = [
                clean_title[:12],
                f"{item['day_date']} · {tod_en}".strip(" ·"),
                f"DAY {d_num:02d} // {tod_badge}",
            ]
            last_day_seen = d_num
            last_tod_bucket = tod_bucket
            shots_since_chap = 0
            act_counter += 1
        elif pos == 0 and len(analyzed_items) < 5:
            chap = [
                episode_title,
                tod_en,
                f"DAY {item['day_num']:02d} // {tod_badge}",
            ]
            last_day_seen = item["day_num"]
            last_tod_bucket = tod_bucket
            shots_since_chap = 0
            act_counter += 1
        elif tod_bucket != last_tod_bucket and shots_since_chap >= 2 and (n_main - pos) >= 2:
            chap = [
                tod_cn,
                tod_en,
                f"CHAPTER {act_counter:02d} // {tod_badge}",
            ]
            last_tod_bucket = tod_bucket
            shots_since_chap = 0
            act_counter += 1
        elif shots_since_chap >= 6 and (n_main - pos) >= 2:
            chap = [
                f"{tod_cn} · 漫游",
                tod_en,
                f"CHAPTER {act_counter:02d} // JOURNEY",
            ]
            shots_since_chap = 0
            act_counter += 1
        else:
            if last_tod_bucket is None:
                last_tod_bucket = tod_bucket
            shots_since_chap += 1

        # Dynamic shot duration calculation snapped to musical beats
        if n_main == 1:
            this_dur = beat_shot_dur
        elif pos == n_main - 1:
            # Let the final closing shot linger warmly for fade-out
            this_dur = snap_to_beat(beat_shot_dur + beat_unit * 2.0, bpm=effective_bpm, min_sec=2.0)
        elif item["user_trimmed"] and item["avail_dur"] <= beat_shot_dur * 1.8:
            this_dur = snap_to_beat(item["avail_dur"], bpm=effective_bpm, min_sec=1.5)
        elif item["star"] or item["keep_audio"]:
            this_dur = snap_to_beat(beat_shot_dur + beat_unit, bpm=effective_bpm, min_sec=2.0)
        else:
            offset_beats = wave_beats[pos % len(wave_beats)]
            target_d = max(1.5, beat_shot_dur + offset_beats * beat_unit)
            this_dur = snap_to_beat(target_d, bpm=effective_bpm, min_sec=1.5)

        # Voiceover block assignment (supports multi-shot vo_group from LLM polish or clean single/paired grouping)
        vo_id: Optional[str] = None
        vo_group: Optional[str] = None
        if has_any_semantics and enable_vo and mode != "broll":
            if story_polish and p_info:
                grp_name = str(p_info.get("vo_group") or f"auto_grp_{pos + 1:02d}").strip()
                vo_txt = str(p_info.get("vo_text") or "").strip()
                vo_group = grp_name
                if vo_txt and grp_name not in emitted_vo_groups:
                    vo_id = f"auto_vo_{len(vo_blocks) + 1:02d}"
                    vo_blocks.append({"id": vo_id, "text": vo_txt})
                    emitted_vo_groups.add(grp_name)
            elif desc and not item["keep_audio"]:
                vo_id = f"auto_vo_{pos + 1:02d}"
                vo_group = f"auto_grp_{pos + 1:02d}"
                vo_blocks.append({"id": vo_id, "text": desc})

        shots.append({
            "cid": c["id"],
            "video": c["sourceFile"],
            "start": item["start"],
            "dur": this_dur,
            "vo": vo_id,
            "vo_group": vo_group,
            "keep_audio": item["keep_audio"],
            "tag": tag,
            "sub": desc[:40] if desc else "",
            "en": en_sub,
            "chap": chap,
            "flash": (chap is not None),
            "punch": False,
            "drift": "in" if pos % 2 == 0 else "out",
            "speed": 1.0,
        })

    ep_label = "Full Trip" if all_days_mode else f"Day {primary_day_num}"
    edl_out: Dict[str, Any] = {
        "title": f"{episode_title} - {ep_label}",
        "geo_prefix": geo_prefix,
        "bpm": effective_bpm,
        "bgm_style": bgm_style,
        "vibe": vibe,
        "aspect": effective_aspect,
        "fps": 30,
        "stabilize": True,
        "vo_blocks": vo_blocks,
        "shots": shots,
    }
    if story_polish:
        if story_polish.get("cover_title"):
            edl_out["cover_title"] = str(story_polish["cover_title"]).strip()
        if story_polish.get("cover_sub"):
            edl_out["cover_sub"] = str(story_polish["cover_sub"]).strip()
    return edl_out


def run_zero_annotation_pipeline(
    footage_dir: str,
    workspace_dir: str,
    out_mp4: str,
    day: Union[int, str, None] = 1,
    mode: str = "auto",
    bpm: Optional[float] = None,
    bgm_style: str = "tropical_120bpm",
    shot_dur: float = 3.0,
    enable_vo: bool = True,
    cover_style: str = "magazine",
    title: str = "光影漫游记",
    geo_prefix: str = "CINEVLOG 4K",
    tts_backend: str = "auto",
    bgm_backend: str = "procedural",
    vibe: str = "film",
    aspect: str = "16:9",
    reuse_roadmap: bool = False,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
) -> Dict[str, Any]:
    """
    One-command end-to-end Travel Vlog production:
    raw folder (or existing Studio roadmap.json) -> CV best-window + optional VLM/ASR/LLM polish
    -> aspect-matched Magazine/Triptych cover -> vibe-graded, beat-synced MP4.
    """
    workspace_abs = os.path.abspath(workspace_dir)
    os.makedirs(workspace_abs, exist_ok=True)
    roadmap_path = os.path.join(workspace_abs, "roadmap.json")

    if progress_callback:
        progress_callback(0, 100, "正在扫描与加载旅行视频素材库...")

    if reuse_roadmap and os.path.isfile(roadmap_path):
        with open(roadmap_path, "r", encoding="utf-8") as f:
            roadmap = json.load(f)
    else:
        roadmap = scan_footage_directory(
            footage_dir=footage_dir, workspace_dir=workspace_abs, project_name=title
        )

    if progress_callback:
        progress_callback(5, 100, "正在智能挑选平稳画面并编排旅行叙事节奏...")

    edl = build_zero_annotation_edl(
        roadmap=roadmap,
        day=day,
        mode=mode,
        bpm=bpm,
        bgm_style=bgm_style,
        shot_dur=shot_dur,
        enable_vo=enable_vo,
        geo_prefix=geo_prefix,
        episode_title=title,
        vibe=vibe,
        aspect=aspect,
    )

    eff_aspect = edl.get("aspect", "16:9")
    day_slug = "all" if _is_all_days_selector(day) else f"day{int(day)}"  # type: ignore
    edl_path = os.path.join(workspace_abs, f"auto_edl_{day_slug}.json")
    with open(edl_path, "w", encoding="utf-8") as f:
        json.dump(edl, f, ensure_ascii=False, indent=2)
    print(f"[Auto-Director] Generated Travel EDL -> {edl_path}")

    # Optional cover generation ('magazine' | 'triptych' | 'none')
    cover_jpg: Optional[str] = None
    c_style = (cover_style or "magazine").lower().strip()
    if c_style != "none":
        if progress_callback:
            progress_callback(12, 100, "正在生成杂志风旅行封面...")
        cover_jpg = os.path.splitext(os.path.abspath(out_mp4))[0] + "_Cover.jpg"
        shots_list = edl["shots"]
        badge_label = "FULL TRIP · 4K" if _is_all_days_selector(day) else f"DAY {int(day):02d} · 4K"  # type: ignore
        cov_title = edl.get("cover_title") or title[:8]
        first_sub = next((s.get("sub") for s in shots_list if s.get("sub") and "HIGHLIGHT" not in s.get("tag", "")), "")
        cov_sub = edl.get("cover_sub") or first_sub or "光影防抖 · 旅途记忆 · 节拍卡点成片"

        if c_style == "triptych" and len(shots_list) >= 3:
            s0, s1, s2 = shots_list[0], shots_list[len(shots_list) // 2], shots_list[-1]
            t0, t1, t2 = cover_jpg + ".0.jpg", cover_jpg + ".1.jpg", cover_jpg + ".2.jpg"
            im0 = extract_hd_frame(s0["video"], float(s0["start"]), t0, aspect=eff_aspect)
            im1 = extract_hd_frame(s1["video"], float(s1["start"]), t1, aspect=eff_aspect)
            im2 = extract_hd_frame(s2["video"], float(s2["start"]), t2, aspect=eff_aspect)
            build_triptych_cover(
                img_left=im0,
                img_top_right=im1,
                img_bot_right=im2,
                out_path=cover_jpg,
                badge_str=badge_label,
                main_title=cov_title,
                sub_hook=cov_sub,
                en_hook="Cinematic Travel Memories & Moments",
                aspect=eff_aspect,
                vibe=vibe,
            )
            for tf in (t0, t1, t2):
                if os.path.exists(tf):
                    os.remove(tf)
        else:
            hero_shot = shots_list[0]
            raw_bg = cover_jpg + ".raw.jpg"
            bg_img = extract_hd_frame(hero_shot["video"], float(hero_shot["start"]), raw_bg, aspect=eff_aspect)
            build_magazine_cover(
                bg_img=bg_img,
                out_path=cover_jpg,
                badge_str=badge_label,
                main_title=cov_title,
                sub_hook=cov_sub,
                en_hook="Cinematic Travel Memories & Editorial Story",
                aspect=eff_aspect,
                vibe=vibe,
            )
            if os.path.exists(raw_bg):
                os.remove(raw_bg)

    res = render_edl_project(
        edl_data=edl,
        workspace_dir=workspace_abs,
        out_mp4=out_mp4,
        roadmap_path=roadmap_path if os.path.isfile(roadmap_path) else None,
        tts_backend=tts_backend,
        bgm_backend=bgm_backend,
        cover_jpg=cover_jpg,
        progress_callback=progress_callback,
    )
    res["cover_jpg"] = cover_jpg
    res["edl_json"] = edl_path

    # Sync finished video & scene timeline back to roadmap.json so Web Studio previews it immediately!
    if os.path.isfile(roadmap_path):
        try:
            with open(roadmap_path, "r", encoding="utf-8") as f:
                rm_latest = json.load(f)
            out_abs = os.path.abspath(out_mp4)
            web_video_url = f"/api/file?path={os.path.basename(out_abs)}"
            if out_abs.startswith(workspace_abs + os.sep):
                rel = os.path.relpath(out_abs, workspace_abs).replace("\\", "/")
                web_video_url = f"/{rel}"
            else:
                rm_latest["lastOutputFile"] = out_abs

            target_day_num = 1 if _is_all_days_selector(day) else int(day)  # type: ignore
            for d_entry in rm_latest.get("days", []):
                if _is_all_days_selector(day) or d_entry.get("day") == target_day_num:
                    d_entry["outputVideo"] = web_video_url
                    d_entry["scenes"] = res.get("scenes", [])
                    if cover_jpg and os.path.isfile(cover_jpg):
                        cov_abs = os.path.abspath(cover_jpg)
                        if cov_abs.startswith(workspace_abs + os.sep):
                            d_entry["outputCover"] = "/" + os.path.relpath(cov_abs, workspace_abs).replace("\\", "/")
                    if not _is_all_days_selector(day):
                        break
            with open(roadmap_path, "w", encoding="utf-8") as f:
                json.dump(rm_latest, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    return res
