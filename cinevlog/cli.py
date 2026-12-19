"""
Unified Command-Line Interface (`cinevlog`) for CineVlog-Agent.
"""

import argparse
import json
import os
import sys

from .auto_director import run_zero_annotation_pipeline
from .covers import build_magazine_cover, build_triptych_cover, extract_hd_frame
from .cv_engine import fmt_mmss, parse_time_str, select_best_subwindows
from .models import (
    LOCAL_VS_CLOUD_GUIDE,
    MODEL_CATALOG,
    analyze_video_frames_vlm,
    detect_available_backends,
    generate_music_track,
    synthesize_speech,
)
from .pipeline import render_edl_project
from .scanner import scan_footage_directory
from .studio import run_studio_server


def cmd_models(_args: argparse.Namespace) -> None:
    avail = detect_available_backends()
    print("=== CineVlog Runtime Environment Status ===")
    for k, v in avail.items():
        status = f"OK ({v})" if v else "Not Detected"
        print(f"  {k:<22}: {status}")

    print("\n=== Local Model <-> Cloud API Switching Guide (see .env.example) ===")
    for item in LOCAL_VS_CLOUD_GUIDE:
        print(f"\n[{item['stage']}]")
        print(f"  * {item['local']}")
        print(f"  * {item['cloud']}")

    print("\n=== Supported AI Models & Licensing Catalog ===")
    for m in MODEL_CATALOG:
        comm = "Commercial-OK" if m["commercial_use"] else "Non-Commercial"
        print(f"- [{m['capability'].upper():<6}] {m['id']}")
        print(f"    Name    : {m['name']} ({m['size']})")
        print(f"    License : {m['license']} ({comm})")
        print(f"    Install : {m['install_cmd']}")


def cmd_scan(args: argparse.Namespace) -> None:
    scan_footage_directory(
        footage_dir=args.footage,
        workspace_dir=args.workspace,
        project_name=args.project,
    )


def cmd_studio(args: argparse.Namespace) -> None:
    run_studio_server(
        workspace_dir=args.workspace,
        footage_dir=args.footage,
        host=args.host,
        port=args.port,
    )


def cmd_analyze(args: argparse.Namespace) -> None:
    with open(args.roadmap, "r", encoding="utf-8") as f:
        roadmap = json.load(f)

    days = roadmap.get("days", [])
    target_days = [d for d in days if args.day is None or d.get("day") == args.day]
    results = {}

    for day_obj in target_days:
        for clip in day_obj.get("clips", []):
            if not clip.get("keep", True):
                continue
            cid = clip["id"]
            t_in = parse_time_str(clip.get("inPoint", "00:00"))
            t_out = min(parse_time_str(clip.get("outPoint", "00:05")), float(clip.get("duration", 5.0)))
            if t_out <= t_in:
                t_in, t_out = 0.0, float(clip.get("duration", 5.0))

            print(f"[CV Analyze] {cid} [{fmt_mmss(t_in)} - {fmt_mmss(t_out)}] ...")
            segs = select_best_subwindows(
                clip["sourceFile"],
                t_in,
                t_out,
                target_dur=args.target_dur,
                num_segments=args.segments,
            )
            entry = {
                "day": day_obj.get("day"),
                "userDesc": clip.get("userDesc", ""),
                "origWindow": [t_in, t_out],
                "selectedSegments": segs,
            }
            if args.vlm:
                print(f"  -> Running VLM keyframe analysis on {cid} ...")
                entry["vlmFrames"] = analyze_video_frames_vlm(
                    clip["sourceFile"], float(clip.get("duration", 5.0))
                )

            results[cid] = entry
            best_str = ", ".join(f"{fmt_mmss(s['start'])}-{fmt_mmss(s['end'])} (score={s['score']})" for s in segs)
            clip["aiScenePlan"] = f"CV最佳平稳窗口: {best_str}"
            print(f"  -> {best_str}")

    with open(args.roadmap, "w", encoding="utf-8") as f:
        json.dump(roadmap, f, ensure_ascii=False, indent=2)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print(f"[Analyze] Saved report -> {args.out}")


def cmd_bgm(args: argparse.Namespace) -> None:
    res = generate_music_track(
        out_wav=args.out,
        duration_sec=args.duration,
        backend=args.backend,
        style=args.style,
        prompt=args.prompt,
        bpm=args.bpm,
    )
    print(f"[BGM] Generated {res['wav']} ({res['duration']}s, {res['bpm']} BPM, {res['license']})")


def cmd_tts(args: argparse.Namespace) -> None:
    res = synthesize_speech(
        text=args.text,
        out_wav=args.out,
        backend=args.backend,
        model=args.model,
        voice=args.voice,
        language=args.language,
        use_cache=False,
    )
    print(f"[TTS] Saved {res['wav']} ({res['duration']}s via {res['backend']})")


def cmd_cover(args: argparse.Namespace) -> None:
    raw_tmp = args.out + ".raw.jpg"
    bg = extract_hd_frame(args.video, args.sec, raw_tmp, aspect=args.aspect)
    if args.style == "triptych":
        raw_2 = args.out + ".raw2.jpg"
        raw_3 = args.out + ".raw3.jpg"
        v2 = args.video2 or args.video
        v3 = args.video3 or args.video
        im2 = extract_hd_frame(v2, args.sec2 if args.sec2 is not None else args.sec + 1.0, raw_2, aspect=args.aspect)
        im3 = extract_hd_frame(v3, args.sec3 if args.sec3 is not None else args.sec + 2.0, raw_3, aspect=args.aspect)
        build_triptych_cover(
            img_left=bg,
            img_top_right=im2,
            img_bot_right=im3,
            out_path=args.out,
            badge_str=args.badge,
            main_title=args.title,
            sub_hook=args.subtitle,
            en_hook=args.en_hook,
            aspect=args.aspect,
            vibe=args.vibe,
        )
        for tf in (raw_2, raw_3):
            if os.path.exists(tf):
                os.remove(tf)
    else:
        build_magazine_cover(
            bg_img=bg,
            out_path=args.out,
            header_str=args.header,
            badge_str=args.badge,
            main_title=args.title,
            sub_hook=args.subtitle,
            en_hook=args.en_hook,
            aspect=args.aspect,
            vibe=args.vibe,
        )
    if os.path.exists(raw_tmp):
        os.remove(raw_tmp)
    print(f"[Cover] Generated {args.style} ({args.aspect}, vibe={args.vibe}) cover -> {args.out}")


def _parse_day_arg(raw_day: str):
    val = str(raw_day).strip().lower()
    if val in ("all", "0", "*", "trip"):
        return "all"
    return int(val)


def cmd_auto(args: argparse.Namespace) -> None:
    run_zero_annotation_pipeline(
        footage_dir=args.footage,
        workspace_dir=args.workspace,
        out_mp4=args.out,
        day=_parse_day_arg(args.day),
        mode=args.mode,
        bpm=args.bpm,
        bgm_style=args.bgm_style,
        shot_dur=args.shot_dur,
        enable_vo=not args.no_vo,
        cover_style=args.cover_style,
        title=args.title,
        geo_prefix=args.geo_prefix,
        tts_backend=args.tts_backend,
        bgm_backend=args.bgm_backend,
        vibe=args.vibe,
        aspect=args.aspect,
        reuse_roadmap=args.reuse_roadmap,
    )


def cmd_render(args: argparse.Namespace) -> None:
    with open(args.edl, "r", encoding="utf-8") as f:
        edl_data = json.load(f)
    if args.vibe:
        edl_data["vibe"] = args.vibe
    if args.aspect:
        edl_data["aspect"] = args.aspect

    render_edl_project(
        edl_data=edl_data,
        workspace_dir=args.workspace,
        out_mp4=args.out,
        roadmap_path=args.roadmap,
        tts_backend=args.tts_backend,
        bgm_backend=args.bgm_backend,
        cover_jpg=args.cover,
    )


def cmd_publish_bilibili(args: argparse.Namespace) -> None:
    from .publishers.bilibili import publish_episodes_bilibili

    with open(args.episodes, "r", encoding="utf-8") as f:
        data = json.load(f)
    episodes = data["episodes"] if isinstance(data, dict) and "episodes" in data else data
    publish_episodes_bilibili(
        episodes=episodes,
        cdp_ws_url=args.cdp_url,
        screenshot_dir=args.screenshots,
        auto_submit=not args.dry_run,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cinevlog",
        description="CineVlog-Agent: AI-Driven Cinematic Vlog Editing Engine & Storyboard Studio",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_models = sub.add_parser("models", help="Inspect supported AI models, licenses, and local backend availability")
    p_models.set_defaults(func=cmd_models)

    p_scan = sub.add_parser("scan", help="Scan raw video clips, create thumbnails, and initialize roadmap.json")
    p_scan.add_argument("--footage", required=True, help="Directory containing raw MP4/MOV clips")
    p_scan.add_argument("--workspace", default=".", help="Project workspace directory (default: current dir)")
    p_scan.add_argument("--project", default="CineVlog_Project", help="Project title")
    p_scan.set_defaults(func=cmd_scan)

    p_studio = sub.add_parser("studio", help="Launch Web Storyboard & 4K Range-Streaming Curation Studio")
    p_studio.add_argument("--workspace", default=".", help="Workspace containing roadmap.json")
    p_studio.add_argument("--footage", default=None, help="Optional override for raw footage directory")
    p_studio.add_argument("--host", default="127.0.0.1", help="Bind host (use 0.0.0.0 for LAN)")
    p_studio.add_argument("--port", type=int, default=8080, help="HTTP port (default: 8080)")
    p_studio.set_defaults(func=cmd_studio)

    p_an = sub.add_parser("analyze", help="Run OpenCV optical-flow stability & sharpness window selection")
    p_an.add_argument("--roadmap", required=True, help="Path to roadmap.json")
    p_an.add_argument("--day", type=int, default=None, help="Analyze specific day number only")
    p_an.add_argument("--target-dur", type=float, default=5.0, help="Target highlight duration in seconds")
    p_an.add_argument("--segments", type=int, default=1, help="Number of highlight sub-segments per clip")
    p_an.add_argument("--vlm", action="store_true", help="Also run Vision LLM keyframe semantic tagging")
    p_an.add_argument("--out", default=None, help="Optional output JSON report path")
    p_an.set_defaults(func=cmd_analyze)

    p_bgm = sub.add_parser("bgm", help="Generate royalty-free procedural or local AI background music")
    p_bgm.add_argument("--out", required=True, help="Output WAV path")
    p_bgm.add_argument("--duration", type=float, default=90.0, help="Duration in seconds")
    p_bgm.add_argument(
        "--style",
        default="acoustic_108bpm",
        choices=["acoustic_108bpm", "tropical_120bpm", "lofi_96bpm"],
    )
    p_bgm.add_argument("--backend", default="procedural", choices=["procedural", "baocut-yue2"])
    p_bgm.add_argument("--prompt", default="sunny acoustic guitar travel vlog instrumental, 108 bpm")
    p_bgm.add_argument("--bpm", type=float, default=None, help="Beat grid BPM; defaults to the selected style")
    p_bgm.set_defaults(func=cmd_bgm)

    p_tts = sub.add_parser("tts", help="Synthesize Vlog voiceover narration via BaoCut / Edge-TTS / OpenAI")
    p_tts.add_argument("--text", required=True, help="Narration text")
    p_tts.add_argument("--out", required=True, help="Output WAV path")
    p_tts.add_argument("--backend", default="auto", choices=["auto", "baocut", "edge-tts", "openai"])
    p_tts.add_argument("--model", default="qwen3-tts-1.7b-customvoice@audio-cpp-q8")
    p_tts.add_argument("--voice", default="Ryan", help="Voice name or clone ID")
    p_tts.add_argument("--language", default="zh")
    p_tts.set_defaults(func=cmd_tts)

    p_cov = sub.add_parser("cover", help="Generate a 16:9 or 9:16 Magazine / Triptych Vlog cover (standalone)")
    p_cov.add_argument("--style", default="magazine", choices=["magazine", "triptych"], help="Cover layout style")
    p_cov.add_argument("--aspect", default="16:9", choices=["16:9", "9:16", "4:3"], help="Cover aspect ratio")
    p_cov.add_argument(
        "--vibe",
        default="film",
        choices=["film", "summer", "sunset", "cinema", "clean"],
        help="Color toning vibe preset",
    )
    p_cov.add_argument("--video", required=True, help="Primary source video file")
    p_cov.add_argument("--sec", type=float, default=1.0, help="Timestamp in seconds for primary frame")
    p_cov.add_argument("--video2", default=None, help="Optional 2nd video for triptych top-right panel")
    p_cov.add_argument("--sec2", type=float, default=None, help="Optional timestamp for triptych top-right panel")
    p_cov.add_argument("--video3", default=None, help="Optional 3rd video for triptych bottom-right panel")
    p_cov.add_argument("--sec3", type=float, default=None, help="Optional timestamp for triptych bottom-right panel")
    p_cov.add_argument("--out", required=True, help="Output JPG path")
    p_cov.add_argument("--header", default="CINEVLOG TRAVELOGUE   //   4K CINEMATIC EDITION")
    p_cov.add_argument("--badge", default="DAY 01 · 4K")
    p_cov.add_argument("--title", required=True, help="Main large editorial title (e.g. 初见西贡)")
    p_cov.add_argument("--subtitle", default="电影级防抖与音画同步剪辑")
    p_cov.add_argument("--en-hook", default="AI-Driven Cinematic Travelogue · 4K HDR")
    p_cov.set_defaults(func=cmd_cover)

    p_auto = sub.add_parser(
        "auto",
        help="One-click Travel Vlog auto-edit from raw video folder or Web Studio roadmap",
    )
    p_auto.add_argument("--footage", required=True, help="Directory containing raw MP4/MOV clips (recursive)")
    p_auto.add_argument("--workspace", default="./auto_workspace", help="Working directory for intermediate files")
    p_auto.add_argument("--out", required=True, help="Final output MP4 path")
    p_auto.add_argument(
        "--day",
        default="1",
        help="Which shooting day to edit (e.g. '1', '2', or 'all' for full-trip compilation)",
    )
    p_auto.add_argument(
        "--aspect",
        default="16:9",
        choices=["16:9", "9:16", "4:3", "auto"],
        help="Output aspect ratio ('16:9' landscape, '9:16' Xiaohongshu/Douyin portrait, or 'auto')",
    )
    p_auto.add_argument(
        "--vibe",
        default="film",
        choices=["film", "summer", "sunset", "cinema", "clean"],
        help="Travel color grading vibe preset (default: 'film' warm Kodak/Fuji look)",
    )
    p_auto.add_argument(
        "--mode",
        default="auto",
        choices=["auto", "ai", "broll"],
        help="'auto' uses VLM+ASR if available else offline B-Roll; 'ai' requires VLM; 'broll' is 100%% offline zero-model",
    )
    p_auto.add_argument(
        "--cover-style",
        default="magazine",
        choices=["magazine", "triptych", "none"],
        help="Cover style: 'magazine' (single hero), 'triptych' (3-grid collage), or 'none' (skip cover)",
    )
    p_auto.add_argument("--title", default="光影漫游记", help="Episode main title for cover & chapter card")
    p_auto.add_argument("--geo-prefix", default="CINEVLOG 4K", help="Top-left Geo-Stamp prefix")
    p_auto.add_argument("--bpm", type=float, default=None, help="Beat-grid BPM (defaults to the selected music style)")
    p_auto.add_argument(
        "--bgm-style",
        default="acoustic_108bpm",
        choices=["acoustic_108bpm", "tropical_120bpm", "lofi_96bpm"],
        help="Built-in royalty-free soundtrack style (default: 'acoustic_108bpm' indie travel guitar)",
    )
    p_auto.add_argument("--shot-dur", type=float, default=3.0, help="Base shot duration in seconds")
    p_auto.add_argument("--no-vo", action="store_true", help="Disable TTS voiceover narration (subtitles + BGM only)")
    p_auto.add_argument(
        "--reuse-roadmap",
        action="store_true",
        help="Reuse existing workspace/roadmap.json annotations & trims without re-scanning",
    )
    p_auto.add_argument("--tts-backend", default="auto", choices=["auto", "baocut", "edge-tts", "openai"])
    p_auto.add_argument("--bgm-backend", default="procedural", choices=["procedural", "baocut-yue2"])
    p_auto.set_defaults(func=cmd_auto)

    p_ren = sub.add_parser("render", help="Render a full VO-synced, beat-locked, stabilized Cinematic Vlog from EDL")
    p_ren.add_argument("--edl", required=True, help="Path to EDL JSON file")
    p_ren.add_argument("--workspace", default=".", help="Working directory for caches and relative paths")
    p_ren.add_argument("--out", required=True, help="Final output MP4 path")
    p_ren.add_argument("--roadmap", default=None, help="Optional roadmap.json to resolve clip IDs")
    p_ren.add_argument("--cover", default=None, help="Optional cover JPG to embed as attached_pic")
    p_ren.add_argument(
        "--aspect",
        default=None,
        choices=["16:9", "9:16", "4:3"],
        help="Optional override for output aspect ratio (e.g. export 9:16 vertical from same EDL)",
    )
    p_ren.add_argument(
        "--vibe",
        default=None,
        choices=["film", "summer", "sunset", "cinema", "clean"],
        help="Optional override for travel color vibe preset",
    )
    p_ren.add_argument("--tts-backend", default="auto", choices=["auto", "baocut", "edge-tts", "openai"])
    p_ren.add_argument("--bgm-backend", default="procedural", choices=["procedural", "baocut-yue2"])
    p_ren.set_defaults(func=cmd_render)

    p_pub = sub.add_parser("publish-bilibili", help="Batch upload finished Vlogs & covers to Bilibili via Chrome CDP")
    p_pub.add_argument("--episodes", required=True, help="Path to episodes JSON manifest")
    p_pub.add_argument("--cdp-url", default=None, help="Optional Chrome CDP WebSocket URL")
    p_pub.add_argument("--screenshots", default=None, help="Optional directory to save confirmation screenshots")
    p_pub.add_argument("--dry-run", action="store_true", help="Fill upload form without clicking final submit")
    p_pub.set_defaults(func=cmd_publish_bilibili)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
