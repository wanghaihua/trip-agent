"""
Integration & unit tests for everyday travel-sharing upgrades:
- 108 BPM Acoustic Guitar Folk BGM synthesizer
- Smooth ramp audio auto-ducking & window merging
- 9:16 Portrait & 16:9 multi-line subtitle wrapping, color vibes & responsive magazine/triptych covers
- Recursive subfolder scanning, WeChat mmexport timestamps, portrait orientation detection & star/keepAudio persistence
- Full-trip (`day='all'`) mixed horizontal+vertical rendering with frosted-glass blur fill
- Zero-CDN offline Web Studio HTTP Range streaming & API endpoints
"""

import json
import os
import subprocess
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
import numpy as np
from PIL import Image

from cinevlog.auto_director import run_zero_annotation_pipeline
from cinevlog.covers import build_magazine_cover, build_triptych_cover
from cinevlog.models.music import generate_music_track
from cinevlog.pipeline import _build_smooth_duck_expr, _merge_duck_windows
from cinevlog.scanner import scan_footage_directory
from cinevlog.studio.server import ThreadedHTTPServer, build_studio_handler
from cinevlog.typography import render_cinematic_hud_layers


class TravelSharingUpgradeTests(unittest.TestCase):
    def test_acoustic_folk_bgm_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav_path = os.path.join(tmp, "acoustic.wav")
            res = generate_music_track(wav_path, duration_sec=2.5, style="acoustic_108bpm")
            self.assertEqual(res["bpm"], 108.0)
            self.assertTrue(os.path.isfile(wav_path) and os.path.getsize(wav_path) > 150000)

    def test_smooth_ducking_window_merge_and_ffmpeg_eval(self):
        merged = _merge_duck_windows([(1.0, 2.5), (3.1, 4.2), (6.5, 7.5)], merge_gap_sec=0.85)
        self.assertEqual(merged, [(1.0, 4.2), (6.5, 7.5)])

        expr = _build_smooth_duck_expr([(0.4, 1.4)], normal_vol=0.48, ducked_vol=0.15)
        self.assertIn("clip(min(", expr)
        # Verify FFmpeg parses and evaluates the smooth ramp expression cleanly
        with tempfile.TemporaryDirectory() as tmp:
            out_wav = os.path.join(tmp, "ducked.wav")
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=2.0",
                    "-af", f"volume='{expr}':eval=frame",
                    out_wav,
                ],
                check=True,
            )
            self.assertTrue(os.path.isfile(out_wav) and os.path.getsize(out_wav) > 10000)

    def test_portrait_9x16_wrapping_and_vibe_covers(self):
        long_cn = "转角遇到一家藏在老巷子里的手冲咖啡馆，微风吹过院子里的三角梅实在太惬意了"
        long_en = "Stumbling upon a cozy hidden courtyard cafe with bougainvillea swaying gently in the afternoon breeze."
        top, sub, chap = render_cinematic_hud_layers(
            1080, 1920,
            tag_text="03:20 PM · 古城小巷咖啡",
            sub_text=long_cn,
            en_sub_text=long_en,
            chapter_info=("午后古城漫步时光", "Afternoon Old Town Stroll", "CHAPTER 02 // AFTERNOON"),
        )
        self.assertEqual(top.shape, (1920, 1080, 4))
        self.assertEqual(sub.shape, (1920, 1080, 4))
        self.assertIsNotNone(chap)

        with tempfile.TemporaryDirectory() as tmp:
            src_img = Image.fromarray(np.full((720, 1280, 3), (80, 140, 200), dtype=np.uint8))
            mag_jpg = os.path.join(tmp, "portrait_mag.jpg")
            tri_jpg = os.path.join(tmp, "portrait_tri.jpg")
            build_magazine_cover(
                src_img, mag_jpg,
                main_title="大理古城漫游日记",
                sub_hook=long_cn,
                aspect="9:16",
                vibe="film",
            )
            build_triptych_cover(
                src_img, src_img, src_img, tri_jpg,
                main_title="海岛周末合集",
                sub_hook="清晨看海 · 午后咖啡 · 橘子海落日余晖",
                aspect="9:16",
                vibe="sunset",
            )
            with Image.open(mag_jpg) as im_m:
                self.assertEqual(im_m.size, (1080, 1920))
            with Image.open(tri_jpg) as im_t:
                self.assertEqual(im_t.size, (1080, 1920))

    def test_recursive_scanner_mixed_aspect_full_trip_and_studio_api(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw_root = Path(tmp) / "trip_raw"
            sub_day1 = raw_root / "Day1_Phone"
            sub_day2 = raw_root / "Day2_Pocket"
            work_dir = Path(tmp) / "workspace"
            sub_day1.mkdir(parents=True)
            sub_day2.mkdir(parents=True)

            # Vertical phone clip with WeChat mmexport epoch ms (2024-10-30 11:21:01 UTC -> local)
            clip_wx = sub_day1 / "mmexport1730287261000.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-f", "lavfi", "-i", "testsrc=duration=2.0:size=180x320:rate=24",
                    "-f", "lavfi", "-i", "sine=frequency=330:duration=2.0",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", str(clip_wx),
                ],
                check=True,
            )
            # Landscape DJI clip on another day
            clip_dji = sub_day2 / "DJI_20261102174500_0002_D.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-f", "lavfi", "-i", "testsrc=duration=2.2:size=320x180:rate=24",
                    "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", str(clip_dji),
                ],
                check=True,
            )

            rm = scan_footage_directory(str(raw_root), str(work_dir), "周末双日游")
            self.assertEqual(len(rm["days"]), 2)
            c1 = rm["days"][0]["clips"][0]
            c2 = rm["days"][1]["clips"][0]
            self.assertEqual(c1["orientation"], "portrait")
            self.assertEqual(c2["orientation"], "landscape")
            self.assertIn("Day1_Phone/", c1["fileName"])

            # Annotate with Studio flags (star + keepAudio + userDesc + trim) and verify rescan preserves them
            c1["star"] = True
            c1["keepAudio"] = True
            c1["userDesc"] = "街角偶遇超好喝的冰拿铁"
            c1["inPoint"] = "00:00"
            c1["outPoint"] = "00:02"
            with open(work_dir / "roadmap.json", "w", encoding="utf-8") as f:
                json.dump(rm, f, ensure_ascii=False)

            rm_rescan = scan_footage_directory(str(raw_root), str(work_dir), "周末双日游")
            self.assertTrue(rm_rescan["days"][0]["clips"][0]["star"])
            self.assertTrue(rm_rescan["days"][0]["clips"][0]["keepAudio"])

            # Render full-trip ('all') in 9:16 portrait mixing portrait & landscape clips with film vibe
            out_mp4 = str(work_dir / "output" / "trip_9x16.mp4")
            res = run_zero_annotation_pipeline(
                footage_dir=str(raw_root),
                workspace_dir=str(work_dir),
                out_mp4=out_mp4,
                day="all",
                mode="broll",
                bgm_style="acoustic_108bpm",
                vibe="film",
                aspect="9:16",
                shot_dur=1.5,
                enable_vo=False,
                cover_style="triptych",
                title="周末双日游",
                reuse_roadmap=True,
            )
            self.assertTrue(os.path.isfile(res["output_mp4"]) and os.path.getsize(res["output_mp4"]) > 25000)

            # Test offline Web Studio Server endpoints & nested subfolder Range streaming
            handler_cls = build_studio_handler(str(work_dir), str(raw_root))
            httpd = ThreadedHTTPServer(("127.0.0.1", 0), handler_cls)
            port = httpd.server_address[1]
            t = threading.Thread(target=httpd.serve_forever, daemon=True)
            t.start()
            try:
                base_url = f"http://127.0.0.1:{port}"
                with urllib.request.urlopen(f"{base_url}/", timeout=5) as r_html:
                    html = r_html.read().decode("utf-8")
                    self.assertNotIn("cdn.tailwindcss.com", html)
                    self.assertIn("立即合成旅行成片", html)

                with urllib.request.urlopen(f"{base_url}/api/render/status", timeout=5) as r_st:
                    st_data = json.loads(r_st.read().decode("utf-8"))
                    self.assertFalse(st_data["running"])

                req_vid = urllib.request.Request(
                    f"{base_url}/api/video?file={urllib.parse.quote(c1['fileName'])}",
                    headers={"Range": "bytes=0-255"},
                )
                with urllib.request.urlopen(req_vid, timeout=5) as r_vid:
                    self.assertEqual(r_vid.status, 206)
                    self.assertEqual(len(r_vid.read()), 256)
            finally:
                httpd.shutdown()
                httpd.server_close()


if __name__ == "__main__":
    unittest.main()
