---
name: cinevlog-auto-edit
description: AI-driven cinematic Vlog editing workflow and toolkit. Turns raw camera/phone footage into stabilized, VO-synced, beat-locked 16:9 travel/lifestyle Vlogs with kinetic editorial magazine typography, custom covers, and auto-ducked royalty-free BGM.
version: 0.1.0
tags: [video-editing, vlog, opencv-stabilization, kinetic-typography, qwen3-tts, beat-sync, ffmpeg]
---

# CineVlog Auto-Edit Skill

Use this skill whenever the user wants to turn raw video clips (DJI Pocket/Action, GoPro, iPhone, mirrorless camera) into a polished, cinematic Vlog with stabilization, bilingual magazine typography, natural voiceover narration, beat-locked cuts, and custom covers.

## Prerequisites Check

First inspect available tools and AI backends on the machine:

```bash
cinevlog models
```

Required system binary: `ffmpeg` (and `ffprobe`) on `PATH`, plus Python packages `numpy`, `opencv-python`, `Pillow` (`pip install -e .`).

---

## Fast Path: Zero-Annotation One-Command Auto-Edit

When the user hands you a folder of raw unannotated videos and says *"just edit these automatically without me tagging anything"*:

```bash
# Uses local Ollama (qwen2.5vl:7b) or VISION_API_KEY + TTS if available, or `--mode broll` for 0-model offline beat-cut:
# Add `--day all` for multi-day trip compilation, `--aspect 9:16` for Xiaohongshu/Douyin vertical share,
# `--vibe film|summer|sunset|cinema|clean`, and `--bgm-style acoustic_108bpm|tropical_120bpm|lofi_96bpm`:
cinevlog auto --footage <RAW_VIDEO_DIR> --workspace <PROJECT_DIR> --out <PROJECT_DIR>/output/Auto_Vlog.mp4 --title "旅途漫游记" --vibe film --bgm-style acoustic_108bpm
```

If you (the AI Agent) have built-in multimodal image viewing (`read_file` on extracted frames), you can also inspect keyframes directly after `cinevlog scan` + `cinevlog analyze`, author a rich bespoke `<PROJECT_DIR>/edl.json` yourself, and run `cinevlog render` — zero external Vision API key required!

---

## Standard 6-Stage Fine-Control Agent Workflow

### Stage 1: Scan Raw Footage & Launch Web Storyboard Studio

Scan the user's raw video folder to group clips chronologically by shooting date (`Day 1..N`), generate 480p thumbnails, and build `roadmap.json`:

```bash
cinevlog scan --footage <RAW_VIDEO_DIR> --workspace <PROJECT_DIR> --project "My_Travel_Vlog"
```

If the user wants to visually preview 4K clips and write short notes or trim In/Out points in their browser first, launch the local Studio server:

```bash
cinevlog studio --workspace <PROJECT_DIR> --port 8080
```

### Stage 2: OpenCV Non-Shake Window Selection (& Optional VLM/ASR Tagging)

Before writing an Edit Decision List (EDL), run the OpenCV optical-flow & Laplacian sharpness scorer so you never cut into blurry frames, blank sky/ground pans, or heavy gimbal jerks:

```bash
cinevlog analyze --roadmap <PROJECT_DIR>/roadmap.json --target-dur 5.0 --out <PROJECT_DIR>/analysis.json
```

- Add `--vlm` if `VISION_API_KEY` is configured and `userDesc` is empty, so keyframes are automatically described by a Vision LLM.
- If clips contain important on-camera speech, call `cinevlog.models.transcribe_media(clip_path)` to extract timestamped dialogue.

### Stage 3: Author a VO-Synced & Beat-Locked EDL (`edl.json`)

Follow these editorial principles when authoring `<PROJECT_DIR>/edl.json` (see `examples/sample_edl.json` for exact schema):

1. **Cold-Open Highlight Montage (First 4–6 seconds)**:
   - Place 4–6 fast 1.0s shots (`"dur": 1.0`, `"punch": true`) from the most visually striking clips at the start, with `"tag": "HIGHLIGHT · ..."` and the main episode title in `"chap"`.
2. **Colloquial, Relaxed Voiceover (`vo_blocks`)**:
   - Write natural, conversational narration as if chatting with a friend — avoid stiff broadcast/documentary clichés.
   - Group related shots under `"vo_group": "g1"` and attach `"vo": "vo_01"` to the first shot of the group.
   - **Never worry about voiceover truncation**: `cinevlog render` automatically measures the synthesized TTS WAV duration, adds breathing room (`vo_breathing_sec`, default `0.75s`), and snaps the group's total duration upward to an exact musical beat multiple (`0.5s` at `120 BPM`)!
3. **Editorial Magazine Typography**:
   - `"tag"`: `"HH:MM AM · 地标名称"` (renders top-left with amber accent bar and GPS/project prefix `geo_prefix`).
   - `"sub"` & `"en"`: Concise Chinese line + idiomatic English documentary subtitle.
   - `"chap"`: `["中文大标题", "English Chapter Title", "CHAPTER 01 // ACT"]` at the first shot of each narrative act (3–6 chapters per episode, ideally aligned with Morning / Afternoon / Golden Hour / Nightfall).
   - Use `"flash": true` sparingly on chapter transitions only (renders a gentle warm film-burn glow).
   - Set `"vibe": "film"` (`"film"` | `"summer"` | `"sunset"` | `"cinema"` | `"clean"`), `"aspect": "16:9"` (or `"9:16"` for portrait sharing), `"keep_audio": true` on shots with great live ambient/dialogue sound, and `"drift": "in"` / `"out"` for subtle Ken Burns camera breathing.

### Stage 4: Generate 16:9 Editorial Magazine Cover

Extract a crisp hero frame and render a high-CTR 1920x1080 magazine thumbnail:

```bash
cinevlog cover \
  --video <HERO_CLIP_MP4> \
  --sec <TIMESTAMP_SEC> \
  --title "四字主标题" \
  --subtitle "副标题亮点钩子 · 地点与体验" \
  --en-hook "English Editorial Subtitle · 4K Travelogue" \
  --badge "DAY 01 · 4K" \
  --out <PROJECT_DIR>/output/Cover_Magazine.jpg
```

### Stage 5: Render Final Stabilized & Auto-Ducked MP4

Execute the master pipeline (TTS synthesis -> Beat-snap duration solver -> OpenCV affine stabilization -> Kinetic HUD compositing -> Procedural 120BPM BGM or custom BGM -> 3-track dynamic voiceover ducking -> Cover attachment):

```bash
cinevlog render \
  --edl <PROJECT_DIR>/edl.json \
  --roadmap <PROJECT_DIR>/roadmap.json \
  --workspace <PROJECT_DIR> \
  --cover <PROJECT_DIR>/output/Cover_Magazine.jpg \
  --out <PROJECT_DIR>/output/Final_Vlog.mp4
```

### Stage 6: (Optional) Automated Bilibili Publishing via Chrome CDP

Only when explicitly requested by the user and with an authenticated local Chrome session running remote debugging:

```bash
cinevlog publish-bilibili --episodes <PROJECT_DIR>/episodes.json --screenshots <PROJECT_DIR>/output
```
