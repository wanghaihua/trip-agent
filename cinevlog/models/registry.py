"""
Declarative catalog of AI models used in the CineVlog editing pipeline,
with cross-platform runtime discovery and license metadata.
"""

import importlib.util
import os
import shutil
from typing import Any, Dict, List, Optional


def load_dotenv_if_present(search_dir: Optional[str] = None) -> Optional[str]:
    """Lightweight zero-dependency .env loader so users can configure local/cloud APIs via .env."""
    dirs = []
    if search_dir:
        dirs.append(os.path.abspath(search_dir))
    dirs.append(os.getcwd())
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if repo_root not in dirs:
        dirs.append(repo_root)

    for d in dirs:
        env_path = os.path.join(d, ".env")
        if os.path.isfile(env_path):
            with open(env_path, "r", encoding="utf-8") as f:
                for raw_line in f:
                    line = raw_line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k and k not in os.environ:
                        os.environ[k] = v
            return env_path
    return None


# Auto-load .env on module import
LOADED_ENV_FILE = load_dotenv_if_present()


LOCAL_VS_CLOUD_GUIDE: List[Dict[str, str]] = [
    {
        "stage": "1. 视觉看片 (Vision VLM - 零标记看画面写词)",
        "local": "本地模型: qwen2.5vl:7b (Ollama) | 填: VISION_API_URL=http://127.0.0.1:11434/v1/chat/completions, VISION_MODEL=qwen2.5vl:7b, VISION_API_KEY=ollama",
        "cloud": (
            "切换云端: 填 VISION_API_URL + VISION_MODEL + VISION_API_KEY，例如:\n"
            "      - 智谱免费 : VISION_API_URL=https://open.bigmodel.cn/api/paas/v4/chat/completions | VISION_MODEL=glm-4.6v-flash | VISION_API_KEY=<智谱Key>\n"
            "      - 阿里百炼 : VISION_API_URL=https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions | VISION_MODEL=qwen-vl-max | VISION_API_KEY=sk-xxx\n"
            "      - OpenAI   : VISION_API_URL=https://api.openai.com/v1/chat/completions | VISION_MODEL=gpt-4o | VISION_API_KEY=sk-xxx"
        ),
    },
    {
        "stage": "2. 旁白配音 (TTS - 口语化解说合成)",
        "local": "本地模型: --tts-backend baocut | model=qwen3-tts-1.7b-customvoice@audio-cpp-q8 (voice=Ryan) 或 qwen3-tts-1.7b-base@audio-cpp-q8 (voice=library:voc_xxx)",
        "cloud": (
            "切换云端:\n"
            "      - 免Key云端 : --tts-backend edge-tts | EDGE_TTS_VOICE=zh-CN-YunxiNeural (无需API Key)\n"
            "      - 硅基流动  : --tts-backend openai | OPENAI_BASE_URL=https://api.siliconflow.cn/v1 | OPENAI_TTS_MODEL=FunAudioLLM/CosyVoice2-0.5B | OPENAI_TTS_VOICE=FunAudioLLM/CosyVoice2-0.5B:alex | OPENAI_API_KEY=sk-xxx\n"
            "      - OpenAI    : --tts-backend openai | OPENAI_BASE_URL=https://api.openai.com/v1 | OPENAI_TTS_MODEL=gpt-4o-mini-tts | OPENAI_TTS_VOICE=alloy | OPENAI_API_KEY=sk-xxx"
        ),
    },
    {
        "stage": "3. 语音识别 (ASR - 原片同期声转写)",
        "local": "本地模型: --asr-backend funasr (paraformer-zh) 或 --asr-backend baocut (whisper-large-v3-turbo@ggml) 或 --asr-backend whisper (medium)",
        "cloud": (
            "切换云端: --asr-backend openai | 填 ASR_BASE_URL + ASR_MODEL + ASR_API_KEY，例如:\n"
            "      - 硅基流动  : ASR_BASE_URL=https://api.siliconflow.cn/v1 | ASR_MODEL=FunAudioLLM/SenseVoiceSmall | ASR_API_KEY=sk-xxx\n"
            "      - OpenAI    : ASR_BASE_URL=https://api.openai.com/v1 | ASR_MODEL=whisper-1 | ASR_API_KEY=sk-xxx"
        ),
    },
    {
        "stage": "4. 背景配乐 (BGM - 节拍卡点音乐)",
        "local": "本地合成: --bgm-backend procedural (内置0MB无版权 108BPM木吉他民谣 / 120BPM海岛轻快 / 96BPM电钢Lo-Fi) 或 --bgm-backend baocut-yue2",
        "cloud": "外部/云音乐: 在 edl.json 中填写 \"bgm_wav\": \"./你的音乐文件.wav\" (可接入任意 Suno / Udio 导出的音频)",
    },
]


MODEL_CATALOG: List[Dict[str, Any]] = [
    # --- TTS (Voiceover Synthesis) ---
    {
        "id": "qwen3-tts-1.7b-base@audio-cpp-q8",
        "name": "Qwen3-TTS 1.7B Base (Voice Clone / Preset)",
        "capability": "tts",
        "provider": "baocut-local",
        "upstream": "Qwen/Qwen3-TTS-1.7B-Base (GGUF Q8 via audio.cpp)",
        "size": "2.5 GB",
        "license": "Apache-2.0",
        "commercial_use": True,
        "install_cmd": "baocut models install qwen3-tts-1.7b-base@audio-cpp-q8",
        "notes": "Supports zero-shot voice cloning (custom library voice ID) and multilingual Chinese/English Vlog narration.",
    },
    {
        "id": "qwen3-tts-1.7b-customvoice@audio-cpp-q8",
        "name": "Qwen3-TTS 1.7B CustomVoice (Instruction-Steerable)",
        "capability": "tts",
        "provider": "baocut-local",
        "upstream": "Qwen/Qwen3-TTS-1.7B-CustomVoice (GGUF Q8 via audio.cpp)",
        "size": "2.6 GB",
        "license": "Apache-2.0",
        "commercial_use": True,
        "install_cmd": "baocut models install qwen3-tts-1.7b-customvoice@audio-cpp-q8",
        "notes": "Supports natural-language style prompts (--instructions) for casual, conversational Vlog delivery.",
    },
    {
        "id": "edge-tts-neural",
        "name": "Microsoft Edge Neural TTS (Zero-GPU Fallback)",
        "capability": "tts",
        "provider": "edge-tts",
        "upstream": "edge-tts Python package",
        "size": "0 MB (Cloud Stream)",
        "license": "MIT (Client Wrapper)",
        "commercial_use": False,
        "install_cmd": "pip install edge-tts",
        "notes": "Zero local VRAM required; ideal for instant testing without local TTS model weights.",
    },
    {
        "id": "openai-compatible-tts",
        "name": "OpenAI-Compatible TTS API (tts-1 / CosyVoice2 / Fish / Kokoro)",
        "capability": "tts",
        "provider": "openai-api",
        "upstream": "OpenAI / SiliconFlow / vLLM / LocalAI (/v1/audio/speech)",
        "size": "API",
        "license": "Provider-dependent",
        "commercial_use": True,
        "install_cmd": "Set OPENAI_API_KEY and optional OPENAI_BASE_URL",
        "notes": "Works with any OpenAI-compatible speech endpoint.",
    },
    # --- ASR & Speaker Diarization ---
    {
        "id": "whisper-large-v3-turbo@ggml",
        "name": "Whisper Large-v3 Turbo (GGML)",
        "capability": "asr",
        "provider": "baocut-local",
        "upstream": "openai/whisper-large-v3-turbo",
        "size": "835 MB",
        "license": "MIT",
        "commercial_use": True,
        "install_cmd": "baocut models install whisper-large-v3-turbo@ggml",
        "notes": "Fast local word-level timestamp ASR with built-in VAD.",
    },
    {
        "id": "moss-transcribe-diarize@candle",
        "name": "MOSS Transcribe + Speaker Diarization",
        "capability": "asr",
        "provider": "baocut-local",
        "upstream": "MOSS Transcribe (Candle backend) + speaker-diarization@candle",
        "size": "1.7 GB + 31 MB",
        "license": "Apache-2.0 / MIT",
        "commercial_use": True,
        "install_cmd": "baocut models install moss-transcribe-diarize@candle",
        "notes": "Multilingual ASR with native multi-speaker diarization.",
    },
    {
        "id": "openai-whisper-python",
        "name": "OpenAI Whisper (Python PyTorch)",
        "capability": "asr",
        "provider": "whisper-python",
        "upstream": "openai/whisper (medium / large-v3-turbo)",
        "size": "1.4 GB",
        "license": "MIT",
        "commercial_use": True,
        "install_cmd": "pip install openai-whisper",
        "notes": "Sentence-level timestamps across 99 languages.",
    },
    {
        "id": "funasr-paraformer-zh",
        "name": "Alibaba FunASR (paraformer-zh + fsmn-vad + ct-punc)",
        "capability": "asr",
        "provider": "funasr-python",
        "upstream": "ModelScope iic/speech_paraformer-large-vad-punc_asr_nat-zh-cn",
        "size": "1.1 GB",
        "license": "MIT / ModelScope",
        "commercial_use": True,
        "install_cmd": "pip install funasr modelscope torchaudio",
        "notes": "3-5x faster than Whisper on CPU for Mandarin Chinese with character-level timestamps.",
    },
    # --- Music / BGM Generation ---
    {
        "id": "procedural-numpy-synth",
        "name": "CineVlog Procedural BGM Synthesizer (108BPM Acoustic / 120BPM Tropical / 96BPM Lo-Fi)",
        "capability": "music",
        "provider": "builtin",
        "upstream": "Built-in pure NumPy DSP engine (cinevlog.bgm)",
        "size": "0 MB",
        "license": "MIT",
        "commercial_use": True,
        "install_cmd": "Built-in (no extra install)",
        "notes": "100% royalty-free, exact beat-grid locked BGM (Acoustic Guitar Folk, Tropical House, Lo-Fi Rhodes).",
    },
    {
        "id": "yue2-3b@audio-cpp-q8",
        "name": "YuE2 3B Local Music Generation",
        "capability": "music",
        "provider": "baocut-local",
        "upstream": "m-a-p/YuE (3B GGUF Q8 via audio.cpp)",
        "size": "4.2 GB",
        "license": "CC-BY-NC-4.0",
        "commercial_use": False,
        "install_cmd": "baocut models install yue2-3b@audio-cpp-q8",
        "notes": "Non-commercial license (CC-BY-NC-4.0). Use procedural-numpy-synth for commercial uploads.",
    },
    # --- Multimodal Embeddings & Vision VLM ---
    {
        "id": "embeddinggemma2-multimodal@litert-lm",
        "name": "EmbeddingGemma 2 Multimodal 740M / Text 270M",
        "capability": "embed",
        "provider": "baocut-local",
        "upstream": "google/embeddinggemma-2 (LiteRT-LM)",
        "size": "470 MB / 165 MB",
        "license": "Apache-2.0",
        "commercial_use": True,
        "install_cmd": "baocut models install embeddinggemma2-multimodal@litert-lm",
        "notes": "512-dim local semantic clip & text retrieval.",
    },
    {
        "id": "qwen2.5vl:7b@ollama",
        "name": "Qwen2.5-VL 7B / Qwen3-VL (Local Offline Vision Model via Ollama)",
        "capability": "vision",
        "provider": "ollama-local",
        "upstream": "Qwen/Qwen2.5-VL-7B-Instruct (HuggingFace / ModelScope / Ollama)",
        "size": "4.7 GB",
        "license": "Apache-2.0",
        "commercial_use": True,
        "install_cmd": "ollama pull qwen2.5vl:7b",
        "notes": "100% offline zero-annotation clip understanding & storyboard generation without cloud API keys.",
    },
    {
        "id": "openai-compatible-vlm",
        "name": "OpenAI-Compatible Vision LLM (GLM-4.6V-Flash / Qwen-VL / GPT-4o)",
        "capability": "vision",
        "provider": "openai-api",
        "upstream": "Zhipu BigModel / DashScope / OpenAI (/v1/chat/completions)",
        "size": "API",
        "license": "Provider-dependent",
        "commercial_use": True,
        "install_cmd": "Set VISION_API_KEY, VISION_API_URL, VISION_MODEL",
        "notes": "Analyzes sampled 720p keyframes for shot type, camera motion, mood, and scene content.",
    },
]


def resolve_baocut_bin() -> Optional[str]:
    """Locate BaoCut CLI binary across Windows, macOS, and Linux."""
    env_bin = os.environ.get("BAOCUT_BIN", "").strip()
    if env_bin and os.path.isfile(env_bin):
        return env_bin

    for cmd_name in ("baocut", "baocut.cmd", "baocut.exe"):
        found = shutil.which(cmd_name)
        if found:
            return found

    candidates = []
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if local_app_data:
        candidates.append(os.path.join(local_app_data, "BaoCut", "bin", "baocut.cmd"))
        candidates.append(os.path.join(local_app_data, "BaoCut", "bin", "baocut.exe"))

    home = os.path.expanduser("~")
    candidates.extend([
        "/Applications/BaoCut.app/Contents/Resources/bin/baocut",
        os.path.join(home, ".local", "bin", "baocut"),
    ])

    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return None


def detect_available_backends() -> Dict[str, Any]:
    """Probe the current machine for ffmpeg, BaoCut CLI, Python TTS/ASR packages, and API keys."""
    ffmpeg_bin = shutil.which("ffmpeg")
    ffprobe_bin = shutil.which("ffprobe")
    baocut_bin = resolve_baocut_bin()

    return {
        "ffmpeg": bool(ffmpeg_bin),
        "ffprobe": bool(ffprobe_bin),
        "baocut_cli": baocut_bin,
        "edge_tts": importlib.util.find_spec("edge_tts") is not None,
        "whisper_python": importlib.util.find_spec("whisper") is not None,
        "funasr_python": importlib.util.find_spec("funasr") is not None,
        "playwright": importlib.util.find_spec("playwright") is not None,
        "openai_api_key_set": bool(os.environ.get("OPENAI_API_KEY")),
        "vision_api_key_set": bool(os.environ.get("VISION_API_KEY") or os.environ.get("OPENAI_API_KEY")),
        "asr_api_key_set": bool(os.environ.get("ASR_API_KEY") or os.environ.get("OPENAI_API_KEY")),
        "dotenv_loaded": LOADED_ENV_FILE,
    }
