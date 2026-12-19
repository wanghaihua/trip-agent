"""
OpenAI-Compatible Vision LLM (VLM) keyframe semantic analyzer.
Works with GLM-4.6V-Flash, Qwen-VL, GPT-4o, Gemini OpenAI-compatible endpoints, or local vLLM/Ollama VLMs.
"""

import base64
import json
import os
import subprocess
import tempfile
import urllib.request
from typing import Any, Dict, List, Optional


DEFAULT_VISION_PROMPT = (
    "你是一位松弛自然的旅行Vlog创作者。请观察这张旅行视频画面，用日常跟朋友分享的口吻简洁描述画面亮点（18字以内），"
    "并给出2-5字简短地点/主题标签、地道简短的英文纪录片式字幕、景别与画面氛围。"
    "请严格输出JSON对象：{\"description\": \"...\", \"location_tag\": \"...\", \"en\": \"...\", "
    "\"shot_type\": \"...\", \"camera\": \"...\", \"mood\": \"...\"}"
)


def sample_keyframes_720p(video_path: str, duration_sec: float, out_dir: str) -> List[Dict[str, Any]]:
    """
    Adaptive keyframe sampling strategy:
      - <= 20s -> 3 frames (start / middle / end)
      - 20-60s -> 5 frames
      - > 60s  -> every 15s (capped at 8 frames per clip to save tokens)
    """
    if duration_sec <= 20.0:
        n_samples = 3
    elif duration_sec <= 60.0:
        n_samples = 5
    else:
        n_samples = min(8, max(5, int(duration_sec // 15)))

    timestamps = [
        round(duration_sec * (i + 0.5) / n_samples, 1)
        for i in range(n_samples)
    ]

    sampled = []
    for idx, ts in enumerate(timestamps):
        jpg_path = os.path.join(out_dir, f"frame_{idx:02d}.jpg")
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-ss", str(ts),
            "-i", video_path,
            "-vf", "scale=1280:-2",
            "-frames:v", "1",
            "-q:v", "3",
            jpg_path,
        ]
        subprocess.run(cmd, check=False)
        if os.path.isfile(jpg_path):
            sampled.append({"timestamp": ts, "path": jpg_path})
    return sampled


def analyze_video_frames_vlm(
    video_path: str,
    duration_sec: float,
    api_key: Optional[str] = None,
    api_url: Optional[str] = None,
    model: Optional[str] = None,
    prompt: str = DEFAULT_VISION_PROMPT,
) -> List[Dict[str, Any]]:
    """
    Extract 720p keyframes from a video and analyze each frame via an OpenAI-compatible Vision API.
    """
    key = api_key or os.environ.get("VISION_API_KEY") or os.environ.get("OPENAI_API_KEY")
    endpoint = api_url or os.environ.get("VISION_API_URL")
    vlm_model = model or os.environ.get("VISION_MODEL")

    # Auto-fallback to local Ollama OpenAI-compatible endpoint (http://127.0.0.1:11434/v1/chat/completions) if no cloud key is set
    if not key and not endpoint:
        endpoint = "http://127.0.0.1:11434/v1/chat/completions"
        key = "ollama"
        vlm_model = vlm_model or "qwen2.5vl:7b"
    else:
        endpoint = endpoint or "https://open.bigmodel.cn/api/paas/v4/chat/completions"
        key = key or "EMPTY"
        vlm_model = vlm_model or "glm-4.6v-flash"

    results: List[Dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="cinevlog_vlm_") as tmp_dir:
        frames = sample_keyframes_720p(video_path, duration_sec, tmp_dir)
        for item in frames:
            with open(item["path"], "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode("ascii")

            payload = {
                "model": vlm_model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}},
                            {"type": "text", "text": prompt},
                        ],
                    }
                ],
                "max_tokens": 250,
            }

            req = urllib.request.Request(
                endpoint,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {key}",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=45) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                    content = body["choices"][0]["message"]["content"].strip()
            except Exception as exc:
                raise RuntimeError(
                    f"Vision VLM request failed ({endpoint}, model={vlm_model}): {exc}\n"
                    "  [Local Model] Run `ollama pull qwen2.5vl:7b` (uses VISION_API_URL=http://127.0.0.1:11434/v1/chat/completions, VISION_MODEL=qwen2.5vl:7b).\n"
                    "  [Switch to Cloud API] Fill in .env:\n"
                    "    - Zhipu Free : VISION_API_URL=https://open.bigmodel.cn/api/paas/v4/chat/completions | VISION_MODEL=glm-4.6v-flash | VISION_API_KEY=<key>\n"
                    "    - DashScope  : VISION_API_URL=https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions | VISION_MODEL=qwen-vl-max | VISION_API_KEY=sk-xxx\n"
                    "    - OpenAI     : VISION_API_URL=https://api.openai.com/v1/chat/completions | VISION_MODEL=gpt-4o | VISION_API_KEY=sk-xxx"
                ) from exc

            parsed: Dict[str, Any] = {"time": item["timestamp"], "raw": content}
            try:
                start_brace = content.find("{")
                end_brace = content.rfind("}")
                if start_brace != -1 and end_brace != -1:
                    parsed.update(json.loads(content[start_brace : end_brace + 1]))
            except Exception:
                parsed["description"] = content

            results.append(parsed)

    return results


def polish_travel_story_llm(
    clips_digest: List[Dict[str, Any]],
    episode_title: str = "光影漫游记",
    day_summary: str = "",
    api_key: Optional[str] = None,
    api_url: Optional[str] = None,
    model: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Optional single-pass global LLM storyteller that weaves individual clip notes/VLM tags
    into natural friend-chat voiceover groups (`vo_group`), concise bilingual subtitles,
    and an attractive cover hook. Returns None gracefully if no LLM is reachable.
    """
    if not clips_digest:
        return None

    key = api_key or os.environ.get("OPENAI_API_KEY") or os.environ.get("VISION_API_KEY")
    endpoint = api_url or os.environ.get("VISION_API_URL")
    if not endpoint and os.environ.get("OPENAI_BASE_URL"):
        endpoint = os.environ["OPENAI_BASE_URL"].rstrip("/") + "/chat/completions"
    llm_model = model or os.environ.get("VISION_MODEL")

    if not key and not endpoint:
        # Only probe local Ollama if port 11434 is actually listening fast (0.4s timeout)
        endpoint = "http://127.0.0.1:11434/v1/chat/completions"
        key = "ollama"
        llm_model = llm_model or "qwen2.5vl:7b"
        req_timeout = 2.5
    else:
        endpoint = endpoint or "https://open.bigmodel.cn/api/paas/v4/chat/completions"
        key = key or "EMPTY"
        llm_model = llm_model or "glm-4.6v-flash"
        req_timeout = 35.0

    prompt_text = (
        f"你是一位擅长日常旅行分享的Vlog博主，正在剪辑《{episode_title}》。"
        f"{('行程背景：' + day_summary + '。') if day_summary else ''}\n"
        "请把下面按时间排列的镜头素材，串联成松弛、自然、像跟好朋友微信语音聊天一样的旅行叙事（拒绝播音腔、拒绝‘流连忘返/美不胜收’等套话）。\n"
        "可以将相邻2个关联镜头归入同一个 vo_group 共享一段口语旁白（只需在该组第1个镜头填 vo_text，同组后续镜头 vo_text 留空）。\n"
        "每个镜头都请给出简短有画面感的中文短句 sub（18字内）、简短英文 en（10词内）、2-5字地点/场景短标 tag。\n"
        f"输入镜头列表：{json.dumps(clips_digest, ensure_ascii=False)}\n"
        "请严格返回如下JSON格式（shots数组长度必须与输入一致）：\n"
        "{\"cover_title\": \"4-6字标题\", \"cover_sub\": \"一句吸引人的副标题\", "
        "\"shots\": [{\"tag\": \"...\", \"sub\": \"...\", \"en\": \"...\", \"vo_group\": \"g1\", \"vo_text\": \"...\"}]}"
    )

    payload = {
        "model": llm_model,
        "messages": [{"role": "user", "content": prompt_text}],
        "max_tokens": 1200,
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=req_timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"].strip()
        s_idx = content.find("{")
        e_idx = content.rfind("}")
        if s_idx != -1 and e_idx != -1:
            parsed = json.loads(content[s_idx : e_idx + 1])
            if isinstance(parsed.get("shots"), list) and len(parsed["shots"]) == len(clips_digest):
                return parsed
    except Exception:
        return None
    return None
