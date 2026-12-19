"""
Self-Contained Quickstart Demo for CineVlog-Agent!
Generates synthetic shaky test video clips on the fly, runs OpenCV highlight analysis,
renders an Editorial Magazine Cover, synthesizes a 120 BPM Tropical House BGM,
and produces a finished stabilized + kinetic-HUD + auto-mixed MP4 in seconds.

Run:
    python examples/quickstart_demo.py
"""

import os
import subprocess
import sys
import cv2
import numpy as np

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from cinevlog.covers import build_magazine_cover, extract_hd_frame
from cinevlog.cv_engine import select_best_subwindows
from cinevlog.pipeline import render_edl_project


def _create_synthetic_clip(out_mp4: str, duration_sec: float, palette_bgr, label: str, width=1280, height=720, fps=30):
    """Generate a synthetic outdoor-like gradient + geometric landmark scene with simulated handheld jitter."""
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)) or ".", exist_ok=True)
    n_frames = int(round(duration_sec * fps))
    rng = np.random.default_rng(123)

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{width}x{height}", "-r", str(fps),
        "-i", "-",
        "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-shortest",
        out_mp4,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    c_top, c_bot = np.array(palette_bgr[0], dtype=np.float32), np.array(palette_bgr[1], dtype=np.float32)
    grad_y = np.linspace(0.0, 1.0, height, dtype=np.float32).reshape((height, 1, 1))
    base_bg = (c_top * (1.0 - grad_y) + c_bot * grad_y).astype(np.uint8)
    base_bg = np.broadcast_to(base_bg, (height, width, 3)).copy()

    for i in range(n_frames):
        t = i / float(fps)
        # Simulated handheld camera jitter + slow pan
        jx = int(np.sin(t * 2.5) * 18 + rng.normal(0, 2.2))
        jy = int(np.cos(t * 3.1) * 10 + rng.normal(0, 1.8))

        canvas = base_bg.copy()
        # Draw textured architectural silhouettes / sun / waves so optical flow has rich corner features
        sun_x, sun_y = width // 2 + jx + int(t * 25), height // 3 + jy
        cv2.circle(canvas, (sun_x, sun_y), 75, (140, 225, 255), -1, lineType=cv2.LINE_AA)

        for b_idx in range(7):
            bx = 110 + b_idx * 165 + jx
            bh = 160 + (b_idx * 47) % 150
            by = height - 110 - bh + jy
            cv2.rectangle(canvas, (bx, by), (bx + 115, height - 110 + jy), (35 + b_idx * 10, 45 + b_idx * 8, 65), -1)
            # Windows grid for strong Harris/Shi-Tomasi corners
            for wy in range(by + 18, height - 125 + jy, 28):
                for wx in range(bx + 16, bx + 100, 26):
                    cv2.rectangle(canvas, (wx, wy), (wx + 12, wy + 16), (160, 215, 250), -1)

        cv2.putText(canvas, label, (70 + jx, 95 + jy), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2, cv2.LINE_AA)
        if proc.stdin is not None:
            proc.stdin.write(canvas.tobytes())

    if proc.stdin is not None:
        proc.stdin.close()
    proc.wait()


def run_demo():
    demo_dir = os.path.join(REPO_ROOT, "output_demo")
    footage_dir = os.path.join(demo_dir, "raw_footage")
    os.makedirs(footage_dir, exist_ok=True)

    clip1 = os.path.join(footage_dir, "DJI_20261101083000_0001_D.mp4")
    clip2 = os.path.join(footage_dir, "DJI_20261101174500_0002_D.mp4")

    print("1. Generating synthetic test clips with simulated handheld camera shake...")
    _create_synthetic_clip(clip1, 4.5, ((185, 110, 45), (95, 175, 240)), "RAW CLIP 01 - MORNING SKYLINE")
    _create_synthetic_clip(clip2, 4.5, ((85, 45, 95), (55, 145, 250)), "RAW CLIP 02 - GOLDEN SUNSET")

    print("2. Running OpenCV optical-flow & Laplacian stability window scorer...")
    best_win = select_best_subwindows(clip1, 0.0, 4.5, target_dur=2.5, num_segments=1)
    print("   -> Selected best non-shake subwindow:", best_win)

    print("3. Generating 16:9 Warm Film Editorial Magazine Cover...")
    cover_jpg = os.path.join(demo_dir, "Demo_Cover_Magazine.jpg")
    bg_frame = extract_hd_frame(clip2, 1.0, os.path.join(demo_dir, "_tmp_bg.jpg"))
    build_magazine_cover(
        bg_img=bg_frame,
        out_path=cover_jpg,
        header_str="CINEVLOG TRAVEL EDITION   //   QUICKSTART DEMO",
        badge_str="DEMO · FILM VIBE",
        main_title="光影漫游记",
        sub_hook="胶片暖阳调色 · 呼吸感增稳运镜 · 108BPM 木吉他民谣配乐",
        en_hook="Warm Film Color Vibe, Gentle Drift & Acoustic Folk Travel Soundtrack",
        vibe="film",
    )

    print("4. Rendering stabilized Travel Vlog MP4 with Film Vibe & 108BPM Acoustic Folk BGM...")
    edl = {
        "title": "CineVlog Quickstart Demo",
        "geo_prefix": "CINEVLOG // 22.54°N",
        "bpm": 108.0,
        "bgm_style": "acoustic_108bpm",
        "vibe": "film",
        "width": 1280,
        "height": 720,
        "fps": 30,
        "stabilize": True,
        "shots": [
            {
                "cid": "CLIP_01",
                "video": clip1,
                "start": best_win[0]["start"],
                "dur": 2.8,
                "tag": "08:30 AM · 晨光天际线",
                "sub": "清晨第一缕阳光掠过城市天际线，开启一段松弛的旅途",
                "en": "First morning light sweeping across the city skyline.",
                "chap": ["光影漫游 · 序章", "Cinematic Journey Begins", "CHAPTER 01 // MORNING"],
                "flash": True,
                "punch": False,
                "drift": "in",
                "speed": 1.0,
            },
            {
                "cid": "CLIP_02",
                "video": clip2,
                "start": 0.5,
                "dur": 3.3,
                "tag": "17:45 PM · 橘金落日海岸",
                "sub": "傍晚橘金色的落日余晖，在木吉他节拍中定格温柔瞬间",
                "en": "Golden sunset glow drifting gently with the acoustic guitar.",
                "chap": None,
                "flash": False,
                "punch": False,
                "drift": "out",
                "speed": 1.0,
            },
        ],
    }

    final_mp4 = os.path.join(demo_dir, "Demo_CineVlog_Output.mp4")
    result = render_edl_project(
        edl_data=edl,
        workspace_dir=demo_dir,
        out_mp4=final_mp4,
        cover_jpg=cover_jpg,
    )
    print("\n=== Quickstart Demo Complete! ===")
    print("  Cover JPG :", cover_jpg)
    print("  Final MP4 :", result["output_mp4"])


if __name__ == "__main__":
    run_demo()
