"""
Threaded HTTP Range-Streaming Studio Server for 4K Raw Footage Preview,
Atomic Live Roadmap Sync, and In-Browser One-Click Travel Vlog Rendering.
"""

import http.server
import json
import mimetypes
import os
import re
import socketserver
import tempfile
import threading
import time
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, unquote, urlparse

from ..auto_director import run_zero_annotation_pipeline


STUDIO_HTML_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")


class ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _atomic_write_json(target_path: str, payload: Dict[str, Any], lock: threading.Lock) -> None:
    """Thread-safe atomic JSON replacement."""
    encoded = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    parent = os.path.dirname(os.path.abspath(target_path)) or "."
    os.makedirs(parent, exist_ok=True)
    with lock:
        fd, tmp_path = tempfile.mkstemp(prefix=".roadmap.", suffix=".tmp", dir=parent)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(encoded)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp_path, target_path)
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)


def _is_within_root(candidate_path: str, root_dir: str) -> bool:
    cand_real = os.path.realpath(candidate_path)
    root_real = os.path.realpath(root_dir)
    try:
        return os.path.commonpath([root_real, cand_real]) == root_real
    except ValueError:
        return False


def build_studio_handler(workspace_abs: str, footage_abs: str):
    """Create a request handler class bound to `workspace_abs` and `footage_abs` (testable without blocking)."""
    roadmap_file = os.path.join(workspace_abs, "roadmap.json")
    roadmap_lock = threading.Lock()
    render_lock = threading.Lock()
    render_state: Dict[str, Any] = {
        "running": False,
        "step": 0,
        "total": 100,
        "message": "就绪",
        "error": None,
        "output_url": None,
        "cover_url": None,
        "duration_sec": None,
        "updated_at": 0.0,
    }

    def _stream_media_file(handler: http.server.BaseHTTPRequestHandler, target_path: str) -> None:
        file_size = os.path.getsize(target_path)
        mime, _ = mimetypes.guess_type(target_path)
        if not mime or target_path.lower().endswith((".mp4", ".m4v", ".mov")):
            mime = "video/mp4"

        range_header = handler.headers.get("Range")
        if range_header:
            m = re.search(r"bytes=(\d+)-(\d*)", range_header)
            if m:
                start = min(int(m.group(1)), max(0, file_size - 1))
                end = int(m.group(2)) if m.group(2) else file_size - 1
                end = min(max(start, end), max(0, file_size - 1))
                length = max(0, end - start + 1)
                handler.send_response(206)
                handler.send_header("Content-Type", mime)
                handler.send_header("Accept-Ranges", "bytes")
                handler.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
                handler.send_header("Content-Length", str(length))
                handler.end_headers()
                with open(target_path, "rb") as f:
                    f.seek(start)
                    remaining = length
                    while remaining > 0:
                        chunk = f.read(min(65536, remaining))
                        if not chunk:
                            break
                        try:
                            handler.wfile.write(chunk)
                        except (ConnectionResetError, BrokenPipeError):
                            break
                        remaining -= len(chunk)
                return

        handler.send_response(200)
        handler.send_header("Content-Type", mime)
        handler.send_header("Accept-Ranges", "bytes")
        handler.send_header("Content-Length", str(file_size))
        handler.end_headers()
        with open(target_path, "rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                try:
                    handler.wfile.write(chunk)
                except (ConnectionResetError, BrokenPipeError):
                    break

    class StudioRequestHandler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=workspace_abs, **kwargs)

        def log_message(self, format, *args):
            pass

        def end_headers(self):
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, Range")
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            super().end_headers()

        def _send_json(self, status_code: int, payload: Dict[str, Any]) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_OPTIONS(self):
            self.send_response(200)
            self.end_headers()

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path in ("/", "/index.html"):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                with open(STUDIO_HTML_PATH, "rb") as f:
                    self.wfile.write(f.read())
                return

            if parsed.path == "/api/roadmap":
                if os.path.isfile(roadmap_file):
                    with roadmap_lock:
                        with open(roadmap_file, "rb") as f:
                            raw = f.read()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                else:
                    empty = {"project": "CineVlog", "workspace": workspace_abs, "repoDir": footage_abs, "days": []}
                    self._send_json(200, empty)
                return

            if parsed.path == "/api/render/status":
                with render_lock:
                    snap = dict(render_state)
                self._send_json(200, snap)
                return

            if parsed.path == "/api/video":
                qs = parse_qs(parsed.query)
                file_param = qs.get("file", [""])[0].replace("\\", "/").lstrip("/")
                target_path = os.path.join(footage_abs, file_param)
                if not (_is_within_root(target_path, footage_abs) and os.path.isfile(target_path)):
                    # Fallback to basename lookup inside footage_abs
                    alt_path = os.path.join(footage_abs, os.path.basename(file_param))
                    if _is_within_root(alt_path, footage_abs) and os.path.isfile(alt_path):
                        target_path = alt_path
                    else:
                        self.send_error(404, "Video not found")
                        return
                _stream_media_file(self, target_path)
                return

            # Range-capable streaming for rendered MP4/MOV outputs inside workspace_abs
            rel_req = unquote(parsed.path).lstrip("/")
            if rel_req.lower().endswith((".mp4", ".mov", ".m4v")):
                ws_media = os.path.join(workspace_abs, rel_req)
                if _is_within_root(ws_media, workspace_abs) and os.path.isfile(ws_media):
                    _stream_media_file(self, ws_media)
                    return

            return super().do_GET()

        def do_POST(self):
            parsed = urlparse(self.path)
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"

            if parsed.path == "/api/roadmap":
                try:
                    data = json.loads(body)
                    if not isinstance(data, dict):
                        raise ValueError("Roadmap payload must be a JSON object")
                    _atomic_write_json(roadmap_file, data, roadmap_lock)
                    self._send_json(200, {"ok": True})
                except Exception as e:
                    self._send_json(400, {"ok": False, "error": str(e)})
                return

            if parsed.path == "/api/render":
                with render_lock:
                    if render_state["running"]:
                        self._send_json(409, {"ok": False, "error": "已有剪辑任务正在后台运行中，请稍候"})
                        return
                    try:
                        opts = json.loads(body) if body.strip() else {}
                    except Exception as exc:
                        self._send_json(400, {"ok": False, "error": f"Invalid JSON: {exc}"})
                        return

                    day_sel = opts.get("day", 1)
                    title = str(opts.get("title") or "旅途漫游记").strip() or "旅途漫游记"
                    aspect = str(opts.get("aspect") or "16:9")
                    vibe = str(opts.get("vibe") or "film")
                    bgm_style = str(opts.get("bgm_style") or "acoustic_108bpm")
                    cover_style = str(opts.get("cover_style") or "magazine")
                    mode = str(opts.get("mode") or "auto")
                    enable_vo = bool(opts.get("enable_vo", True))
                    shot_dur = float(opts.get("shot_dur", 3.0))

                    day_slug = "FullTrip" if str(day_sel).lower() in ("all", "0") else f"Day{day_sel}"
                    asp_slug = "9x16" if aspect == "9:16" else "16x9"
                    out_rel = f"output/Vlog_{day_slug}_{vibe}_{asp_slug}.mp4"
                    out_mp4 = os.path.join(workspace_abs, out_rel)

                    render_state.update({
                        "running": True,
                        "step": 1,
                        "total": 100,
                        "message": "正在启动旅行剪辑管线...",
                        "error": None,
                        "output_url": None,
                        "cover_url": None,
                        "duration_sec": None,
                        "updated_at": time.time(),
                    })

                def _on_progress(step: int, total: int, msg: str) -> None:
                    with render_lock:
                        render_state["step"] = step
                        render_state["total"] = max(1, total)
                        render_state["message"] = msg
                        render_state["updated_at"] = time.time()

                def _worker() -> None:
                    try:
                        res = run_zero_annotation_pipeline(
                            footage_dir=footage_abs,
                            workspace_dir=workspace_abs,
                            out_mp4=out_mp4,
                            day=day_sel,
                            mode=mode,
                            bgm_style=bgm_style,
                            shot_dur=shot_dur,
                            enable_vo=enable_vo,
                            cover_style=cover_style,
                            title=title,
                            vibe=vibe,
                            aspect=aspect,
                            reuse_roadmap=True,
                            progress_callback=_on_progress,
                        )
                        cov_url = None
                        if res.get("cover_jpg") and os.path.isfile(res["cover_jpg"]):
                            cov_rel = os.path.relpath(res["cover_jpg"], workspace_abs).replace("\\", "/")
                            cov_url = f"/{cov_rel}"
                        with render_lock:
                            render_state.update({
                                "running": False,
                                "step": 100,
                                "total": 100,
                                "message": f"成片已完成 ({res.get('duration_sec', 0)}s)！",
                                "error": None,
                                "output_url": f"/{out_rel}",
                                "cover_url": cov_url,
                                "duration_sec": res.get("duration_sec"),
                                "updated_at": time.time(),
                            })
                    except Exception as exc:
                        with render_lock:
                            render_state.update({
                                "running": False,
                                "message": f"剪辑出错: {exc}",
                                "error": str(exc),
                                "updated_at": time.time(),
                            })

                threading.Thread(target=_worker, daemon=True).start()
                self._send_json(202, {"ok": True, "out_url": f"/{out_rel}"})
                return

            self._send_json(404, {"ok": False, "error": "Unknown API endpoint"})

    return StudioRequestHandler


def run_studio_server(
    workspace_dir: str,
    footage_dir: Optional[str] = None,
    host: str = "127.0.0.1",
    port: int = 8080,
) -> None:
    workspace_abs = os.path.abspath(workspace_dir)
    roadmap_file = os.path.join(workspace_abs, "roadmap.json")

    resolved_footage = footage_dir
    if not resolved_footage and os.path.isfile(roadmap_file):
        try:
            with open(roadmap_file, "r", encoding="utf-8") as f:
                resolved_footage = json.load(f).get("repoDir")
        except Exception:
            pass
    footage_abs = os.path.abspath(resolved_footage or workspace_abs)

    handler_cls = build_studio_handler(workspace_abs, footage_abs)
    server = ThreadedHTTPServer((host, port), handler_cls)
    print(f"[CineVlog Studio] Running at http://{host}:{port}")
    print(f"  Workspace : {workspace_abs}")
    print(f"  Footage   : {footage_abs}")
    server.serve_forever()
