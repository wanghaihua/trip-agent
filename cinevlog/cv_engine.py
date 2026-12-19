"""
OpenCV Computer Vision Engine for CineVlog:
1. Best Sub-Window Highlight Selection:
   - Laplacian variance sharpness & texture bonus
   - Overexposed blank sky / ceiling / blocked-lens penalty
   - Lucas-Kanade (calcOpticalFlowPyrLK) optical flow camera-shake & rotational jitter penalty
   - Chronologically separated Top-K sliding window selection
2. 2D Partial-Affine Optical Flow Video Stabilization:
   - Trajectory smoothing with moving-average kernel & hyperbolic tangent (tanh) soft border clamping
"""

import subprocess
from typing import Any, Dict, List
import cv2
import numpy as np


def parse_time_str(t_str: str) -> float:
    """Parse 'MM:SS', 'HH:MM:SS', or float seconds string into float seconds."""
    if not t_str:
        return 0.0
    if isinstance(t_str, (int, float)):
        return float(t_str)
    parts = [float(p) for p in str(t_str).strip().split(":")]
    if len(parts) == 2:
        return parts[0] * 60.0 + parts[1]
    elif len(parts) == 3:
        return parts[0] * 3600.0 + parts[1] * 60.0 + parts[2]
    return float(parts[0])


def fmt_mmss(sec: float) -> str:
    m = int(sec // 60)
    s = int(sec % 60)
    return f"{m:02d}:{s:02d}"


def select_best_subwindows(
    video_path: str,
    t_in: float,
    t_out: float,
    target_dur: float = 5.0,
    num_segments: int = 1,
    fps_sample: int = 2,
) -> List[Dict[str, Any]]:
    """
    Scan [t_in, t_out] of a video at 240x135 via FFmpeg pipe and pick the highest-scoring
    chronologically separated sub-windows of length `target_dur`.
    """
    dur = max(1.0, t_out - t_in)
    if dur <= target_dur + 1.0:
        return [{"start": round(t_in, 1), "end": round(t_out, 1), "score": 100.0}]

    # Fast representative windowing for ultra-long (>45s) 4K takes
    if dur > 45.0:
        windows: List[Dict[str, Any]] = []
        step = dur / float(max(1, num_segments))
        for s_idx in range(num_segments):
            w_start = t_in + s_idx * step + min(10.0, step * 0.15)
            w_end = min(t_in + (s_idx + 1) * step, w_start + 35.0)
            res = select_best_subwindows(
                video_path, w_start, w_end, target_dur=target_dur, num_segments=1, fps_sample=fps_sample
            )
            windows.extend(res)
        return windows

    w, h = 240, 135
    cmd = [
        "ffmpeg", "-v", "quiet",
        "-ss", str(t_in), "-t", str(dur),
        "-i", video_path,
        "-vf", f"fps={fps_sample},scale={w}:{h}",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    frame_size = w * h * 3

    prev_gray = None
    sec_scores: List[float] = []

    while proc.stdout is not None:
        raw = proc.stdout.read(frame_size)
        if len(raw) < frame_size:
            break
        frame = np.frombuffer(raw, dtype=np.uint8).reshape((h, w, 3))
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # 1. Sky / ceiling / dark-pocket / motion-blur check
        upper = gray[: int(h * 0.6), :]
        upper_lap = cv2.Laplacian(upper, cv2.CV_64F).var()
        upper_bright = float(np.mean(upper))
        mean_bright = float(np.mean(gray))
        full_lap = cv2.Laplacian(gray, cv2.CV_64F).var()

        sky_penalty = 0.0
        if upper_bright > 205 and upper_lap < 75:
            sky_penalty = 50.0
        elif mean_bright < 26.0:
            # Inside pocket, lens cap, or pitch-black ground shot
            sky_penalty = 48.0
        elif full_lap < 38:
            sky_penalty = 40.0

        # Colorful travel scene bonus (ocean blue, greenery, sunset gold, food)
        b_ch, g_ch, r_ch = (
            frame[:, :, 0].astype(np.float32),
            frame[:, :, 1].astype(np.float32),
            frame[:, :, 2].astype(np.float32),
        )
        rg = r_ch - g_ch
        yb = 0.5 * (r_ch + g_ch) - b_ch
        colorfulness = float(np.sqrt(np.var(rg) + np.var(yb)) + 0.3 * np.sqrt(np.mean(rg) ** 2 + np.mean(yb) ** 2))
        color_bonus = min(14.0, colorfulness / 6.5)

        # 2. Lucas-Kanade Optical Flow camera shake & jitter check
        motion_mag = 0.0
        rot_jitter = 0.0
        if prev_gray is not None:
            pts = cv2.goodFeaturesToTrack(prev_gray, maxCorners=80, qualityLevel=0.05, minDistance=10)
            if pts is not None and len(pts) >= 8:
                next_pts, status, _ = cv2.calcOpticalFlowPyrLK(prev_gray, gray, pts, None)
                good_old = pts[status == 1]
                good_new = next_pts[status == 1]
                if len(good_old) >= 6:
                    flow = good_new - good_old
                    dists = np.linalg.norm(flow, axis=1)
                    motion_mag = float(np.median(dists))
                    rot_jitter = float(np.std(dists))
                else:
                    motion_mag = 25.0
            else:
                motion_mag = 20.0

        prev_gray = gray

        shake_penalty = max(0.0, (motion_mag - 9.0) * 4.0) + rot_jitter * 3.0
        # Reward gentle, steady gimbal/walking camera movement over completely dead or jerky frames
        smooth_motion_bonus = 6.0 if (1.2 <= motion_mag <= 7.5 and rot_jitter < 2.8) else 0.0
        texture_bonus = min(28.0, full_lap / 15.0)
        frame_score = 100.0 + texture_bonus + color_bonus + smooth_motion_bonus - shake_penalty - sky_penalty
        sec_scores.append(frame_score)

    if proc.stdout is not None:
        proc.stdout.close()
    proc.wait()

    if not sec_scores:
        return [{"start": round(t_in, 1), "end": round(min(t_out, t_in + target_dur), 1), "score": 0.0}]

    scores_arr = np.array(sec_scores, dtype=np.float32)
    win_frames = max(4, int(target_dur * fps_sample))
    if len(scores_arr) <= win_frames:
        return [{"start": round(t_in, 1), "end": round(t_out, 1), "score": round(float(np.mean(scores_arr)), 1)}]

    kernel = np.ones(win_frames, dtype=np.float32) / float(win_frames)
    conv = np.convolve(scores_arr, kernel, mode="valid")

    chosen: List[Dict[str, Any]] = []
    min_gap_frames = int(max(target_dur * 1.5, dur / (num_segments + 1)) * fps_sample)
    conv_copy = conv.copy()

    for _ in range(num_segments):
        best_idx = int(np.argmax(conv_copy))
        best_score = float(conv_copy[best_idx])
        if best_score < -500:
            break
        s_time = round(t_in + best_idx / float(fps_sample), 1)
        e_time = round(min(t_out, s_time + target_dur), 1)
        chosen.append({"start": s_time, "end": e_time, "score": round(best_score, 1)})
        low = max(0, best_idx - min_gap_frames)
        high = min(len(conv_copy), best_idx + min_gap_frames)
        conv_copy[low:high] = -9999.0

    chosen.sort(key=lambda x: x["start"])
    return chosen


def compute_stabilization_corrections(
    frames: List[np.ndarray],
    smooth_strength: float = 0.65,
    max_radius: int = 14,
) -> np.ndarray:
    """
    Estimate 2D similarity transforms (dx, dy, da) across `frames` on a 480x270 proxy
    and return per-frame stabilization deltas `(smoothed - trajectory) * smooth_strength`.
    """
    n_frames = len(frames)
    if n_frames <= 5:
        return np.zeros((max(1, n_frames - 1), 3), dtype=np.float32)

    h, w = frames[0].shape[:2]
    proxy_w, proxy_h = 480, 270
    scale_x, scale_y = w / float(proxy_w), h / float(proxy_h)

    transforms = np.zeros((n_frames - 1, 3), dtype=np.float32)
    prev_small = cv2.resize(cv2.cvtColor(frames[0], cv2.COLOR_BGR2GRAY), (proxy_w, proxy_h))

    for i in range(n_frames - 1):
        curr_small = cv2.resize(cv2.cvtColor(frames[i + 1], cv2.COLOR_BGR2GRAY), (proxy_w, proxy_h))
        prev_pts = cv2.goodFeaturesToTrack(
            prev_small, maxCorners=150, qualityLevel=0.01, minDistance=20, blockSize=3
        )
        dx, dy, da = 0.0, 0.0, 0.0
        if prev_pts is not None and len(prev_pts) >= 8:
            curr_pts, status, _ = cv2.calcOpticalFlowPyrLK(prev_small, curr_small, prev_pts, None)
            idx = np.where(status == 1)[0]
            if len(idx) >= 8:
                m, _ = cv2.estimateAffinePartial2D(prev_pts[idx], curr_pts[idx])
                if m is not None:
                    dx = float(m[0, 2]) * scale_x
                    dy = float(m[1, 2]) * scale_y
                    da = float(np.arctan2(m[1, 0], m[0, 0]))
        transforms[i] = [dx, dy, da]
        prev_small = curr_small

    trajectory = np.cumsum(transforms, axis=0)
    smoothed = np.copy(trajectory)
    radius = min(max_radius, max(3, n_frames // 3))
    kernel = np.ones(2 * radius + 1, dtype=np.float32) / float(2 * radius + 1)
    for c in range(3):
        padded = np.pad(trajectory[:, c], (radius, radius), mode="edge")
        smoothed[:, c] = np.convolve(padded, kernel, mode="valid")

    return (smoothed - trajectory) * float(smooth_strength)


def warp_stabilized_frame(
    frame: np.ndarray,
    delta_x: float,
    delta_y: float,
    delta_a: float,
    base_zoom: float = 1.045,
    punch_boost: float = 0.0,
) -> np.ndarray:
    """
    Apply stabilized 2D similarity warp with hyperbolic tangent soft clamping and border reflection.
    """
    h, w = frame.shape[:2]
    cx, cy = w / 2.0, h / 2.0
    max_dx, max_dy, max_da = w * 0.035, h * 0.035, 0.035

    dx = float(max_dx * np.tanh(delta_x / max_dx)) if max_dx > 0 else 0.0
    dy = float(max_dy * np.tanh(delta_y / max_dy)) if max_dy > 0 else 0.0
    da = float(max_da * np.tanh(delta_a / max_da)) if max_da > 0 else 0.0

    zoom = base_zoom + punch_boost
    cos_a = np.cos(da) * zoom
    sin_a = np.sin(da) * zoom

    m = np.zeros((2, 3), dtype=np.float32)
    m[0, 0], m[0, 1] = cos_a, -sin_a
    m[1, 0], m[1, 1] = sin_a, cos_a
    m[0, 2] = (1.0 - cos_a) * cx + sin_a * cy + dx
    m[1, 2] = -sin_a * cx + (1.0 - cos_a) * cy + dy

    return cv2.warpAffine(frame, m, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
