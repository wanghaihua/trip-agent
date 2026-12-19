# CineVlog-Agent 🎬

[![License: MIT](https://img.shields.io/badge/License-MIT-f59e0b.svg)](./LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB.svg)](https://www.python.org/)
[![LINUX DO](https://img.shields.io/badge/认可社区-LINUX%20DO-ffb000.svg?labelColor=1e293b)](https://linux.do/)

> **拍了一堆旅行/日常视频懒得剪？交给它自动出片。**  
> 自动挑出不抖的好镜头 · 胶片/夏日色彩氛围 · `16:9` 横屏 & `9:16` 小红书/朋友圈竖屏 · 呼吸感运镜 · 木吉他/海岛/Lo-Fi 无版权配乐 · 浏览器内一键出片

[English README](./README_EN.md) · [详细模型清单与商用协议 (MODELS.md)](./MODELS.md) · [AI 助手技能文件 (SKILL.md)](./SKILL.md) · [LINUX DO 社区](https://linux.do/)

🎬 **在线演示视频**：[富国岛度假Day2：顶楼直视无敌海景！去餐厅被服务员突然飙韩语？夜晚海滩火焰大秀直接值回票价｜越南5日游 Vlog_哔哩哔哩_bilibili](https://www.bilibili.com/video/BV1T4sq62EBf/)

---

## 这是什么？（一句话看懂）

平时出去玩用大疆 Pocket、运动相机或手机拍了几十段视频，导进电脑后往往懒得打开剪映一段段挑镜头、对齐音乐、敲字幕。

**CineVlog-Agent** 就是一个用代码全自动剪 Vlog 的工具（也可以作为 Claude Code / Antigravity / Cursor 的技能插件）：
- **更懂日常旅行氛围感**：内置 `film`（胶片暖阳）、`summer`（夏日清透）、`sunset`（落日余晖）、`cinema`（电影质感）、`clean`（原片直出）五种色彩氛围，搭配温和的镜头推拉呼吸感与木吉他民谣轻音乐（`acoustic_108bpm`），告别僵硬模板感。
- **横屏 B 站大片 & 竖屏小红书/朋友圈一键通吃**：支持 `--aspect 16:9`、`--aspect 9:16` 竖屏或 `--aspect auto` 自动跟随素材比例；手机竖拍与相机横拍混剪时自动生成高级毛玻璃渐变背景填充，不再留死黑边。
- **支持“全自动盲剪”和“网页点选直接出片”两种玩法**：
  - **懒人全自动**：直接扔给它一个视频文件夹（含多层子目录、微信保存的 `mmexport` 视频），支持单日或 `--day all` 整趟旅程合集一键成片；
  - **零联网依赖网页工作台**：在浏览器里点开看 4K 原片、一键点击截取入点/出点、勾选“保留现场原声/高光镜头”、随手记一句随感，**直接在网页顶部点“立即合成旅行成片”即可在线预览与下载**！
- **旁白与现场原声平滑混音**：自动对齐音乐节拍不截断旁白；有人说话或勾选“保留现场原声”时，背景音乐采用平滑斜坡自动渐弱闪避，不再突兀跳变。

---

## 第 1 步：安装与 10 秒测试（只需 1 分钟）

### 1. 确保电脑装了 `FFmpeg` 和 `Python 3.9+`
如果还没装 `ffmpeg`，在终端运行一行命令即可：
- **Windows (PowerShell)**：`winget install Gyan.FFmpeg`（装完重启一下终端）
- **macOS**：`brew install ffmpeg`
- **Ubuntu / Debian**：`sudo apt install ffmpeg`

### 2. 下载本项目并安装
```bash
git clone https://github.com/fulln/cinevlog-agent.git
cd cinevlog-agent
pip install -e .
```

### 3. 马上测试能不能跑（不用准备任何视频！）
直接运行自带的演示脚本：
```bash
python examples/quickstart_demo.py
```
等大约 10 秒，打开生成的 `output_demo` 文件夹：
- `Demo_Cover_Magazine.jpg`：自动生成的 16:9 杂志风封面图
- `Demo_CineVlog_Output.mp4`：自动防抖 + 双语动态字幕 + 120BPM 卡点音乐的成品视频

看到这两个文件，说明环境已经 100% 装好了！

---

## 第 2 步：开始剪你的视频（两种玩法任选）

### 👉 玩法一：我懒得打任何标记，直接扔文件夹全自动剪！

把你拍的 `.mp4` / `.mov` 视频放在同一个文件夹里（比如 `D:\我的旅行视频`），直接在终端运行：

#### A. 最简单：纯音乐卡点大片（不用装任何 AI 大模型、也不用填任何 API Key）
```bash
cinevlog auto --footage "D:\我的旅行视频" --out "./成片_音乐卡点.mp4" --title "周末漫游记" --mode broll
```
> 它会自动按拍摄时间排序、挑每段最稳的画面防抖、加上左上角拍摄时间标签、配上自带的无版权轻快音乐踩点切镜头，并生成一张封面图。

#### B. 带 AI 自动看画面写字幕 + 自动配口语旁白
（需要先按下面【第 3 步】配好免费云 API 或本地模型）
```bash
cinevlog auto --footage "D:\我的旅行视频" --out "./成片_带解说.mp4" --title "山海漫游记"
```

#### 💡 日常旅行分享最常用的可选开关（想换风格直接加在命令后面）：
- **发小红书 / 抖音 / 朋友圈竖屏（9:16）**：加 `--aspect 9:16`（或 `--aspect auto` 自动检测素材横竖比例）
- **整趟多日旅行剪成一支合集**：加 `--day all`（拍了好几天只想剪第 2 天则加 `--day 2`）
- **切换旅行色彩氛围滤镜**：加 `--vibe film`（默认胶片暖阳）/ `summer`（夏日海岛清透）/ `sunset`（落日余晖）/ `cinema`（电影对比）/ `clean`（原片直出）
- **切换无版权配乐风格**：默认 `acoustic_108bpm`（木吉他民谣漫游），也可加 `--bgm-style tropical_120bpm`（海岛轻快节拍）或 `lofi_96bpm`（慵懒电钢琴）
- **换成三宫格拼贴封面 / 不要封面**：加 `--cover-style triptych` 或 `--cover-style none`（默认 `magazine` 单图杂志风，封面也会自动适配横竖屏与氛围色调）
- **只要字幕和音乐，不要人声配音**：加 `--no-vo`

---

### 👉 玩法二：我想先在网页里看视频、挑镜头、写两句备注再剪！

如果你想自己决定哪些镜头留下、或者写几句真实的旅行吐槽（比如“大早上跑去粉红教堂结果在维修”），用自带的网页工作台最舒服：

#### ① 扫描你的视频文件夹
```bash
cinevlog scan --footage "D:\我的旅行视频" --workspace "./我的项目" --project "越南五日游"
```
> 自动按拍摄日期把视频分成 `Day 1`、`Day 2`……并生成缩略图。

#### ② 启动网页标记工作台
```bash
cinevlog studio --workspace "./我的项目" --port 8080
```
打开浏览器访问 **http://127.0.0.1:8080** （纯本地离线可用，如果想在手机/iPad 上躺着看片打标记，命令后面加 `--host 0.0.0.0`，用局域网 IP 访问）：
1. **点缩略图看 4K 原片 + 一键打点截取**：在预览播放器下方直接点击 `⬅ 设当前秒为入点` / `设当前秒为出点 ➡`，不用手算秒数；
2. **旅行专属标记**：勾选 `★ 高光镜头`（优先放入片头快切蒙太奇）、`🎙️ 保留现场原声`（保留笑声/海浪/现场对话并自动压低背景乐），随手写一句拍摄随感；
3. **网页内一键合成出片**：直接在页面上方选择画幅（`16:9` / `9:16`）、氛围滤镜（胶片暖阳/夏日清透/落日余晖）、配乐风格与剪辑范围（单日/全行程合集），点击 **「✨ 立即合成旅行成片」**，完成后直接在网页内播放与下载成片和封面！

#### ③ （进阶）配合 AI 助手深度定制分镜
网页里写完备注后，如果你想更精细地定制旁白台词，也可以：
- **交给 AI 助手精剪**：在 Claude Code / Antigravity / Cursor 里直接对 AI 说：
  > *“读取 `./我的项目/roadmap.json` 里我写的备注，按 `SKILL.md` 帮我编排旁白和双语字幕，剪成一期 Vlog！”*
- **或者复用网页备注命令行出片**：
  ```bash
  cinevlog auto --footage "D:\我的旅行视频" --workspace "./我的项目" --reuse-roadmap --day all --aspect 9:16 --vibe film --out ./旅行合集_竖屏.mp4
  ```

---

### 👉 单独使用某个小工具

```bash
# 1. 只想从视频里截一帧做一张“单图杂志风”封面：
cinevlog cover --style magazine --video "./某段视频.mp4" --sec 3.5 --title "初见西贡" --subtitle "凌晨落地 · 街头暴走" --out "./封面A.jpg"

# 2. 只想用三段视频拼一张“三宫格”封面：
cinevlog cover --style triptych --video "./视频1.mp4" --video2 "./视频2.mp4" --video3 "./视频3.mp4" --title "胡志明美食" --out "./封面B.jpg"

# 3. 只想生成一段 90 秒的无版权背景音乐（不怕平台版权警告）：
cinevlog bgm --out "./音乐.wav" --duration 90 --style tropical_120bpm

# 4. 自动批量上传成片和封面到 B 站（需本机 Chrome 开启远程调试端口并登录 B 站）：
cinevlog publish-bilibili --episodes ./examples/sample_episodes.json
```

---

## 第 3 步：AI 模型怎么配？（本地模型 vs 云端 API）

> **先看这句**：如果你只是跑 `--mode broll` 纯音乐卡点剪辑，**下面全都可以不装、不配！**  
> 只有当你想让 AI **“自动看懂视频画面写词”** 或 **“自动开口念旁白”** 时，才需要从下面选一种方案：

先把项目根目录的 [`.env.example`](./.env.example) 复制一份并改名为 **`.env`**：
```bash
cp .env.example .env
```
（程序启动时会自动读取 `.env` 里的配置。）

---

### 方案 A：电脑没独立显卡 / 不想下载几个 G 的大模型（用免费或低成本云服务）

1. **装一个免费的微软配音库（0 显存、免 Key）**：
   ```bash
   pip install edge-tts
   ```
2. **打开 `.env` 文件，填入视觉大模型 API（用来自动看懂视频画面）**：  
   以**智谱免费视觉模型 `glm-4.6v-flash`** 为例（去 `open.bigmodel.cn` 注册拿个免费 Key），在 `.env` 里取消注释并填这 3 行就够了：
   ```env
   VISION_API_URL=https://open.bigmodel.cn/api/paas/v4/chat/completions
   VISION_MODEL=glm-4.6v-flash
   VISION_API_KEY=把这里换成你的智谱API_Key
   ```
   配好后直接跑 `cinevlog auto --footage "你的视频目录" --out "成片.mp4"` 就能自动看片写字幕 + 配旁白了！

---

### 方案 B：想 100% 本地离线运行（断网可用、不花 API 钱）

按需下载下面 3 个开源模型到本机即可（不用改代码，程序会自动识别本机服务）：

1. **本地看懂视频画面（约 4.7 GB）**：安装 [Ollama](https://ollama.com)，然后终端运行：
   ```bash
   ollama pull qwen2.5vl:7b
   ```
2. **本地合成自然口语旁白（约 2.6 GB）**：安装 [BaoCut](https://baocut.com)，然后终端运行：
   ```bash
   baocut models install qwen3-tts-1.7b-customvoice@audio-cpp-q8
   ```
3. **（可选）本地识别视频里你说话的原声（约 1.1 GB，国内魔搭满速下载）**：
   ```bash
   pip install funasr modelscope torchaudio
   ```

---

### 🔄 本地模型 ↔ 云端 API 切换速查表（想换平台时改哪里？）

你随时可以在终端运行 `cinevlog models` 查看本机状态和下面的切换提示：

| 功能模块 | 用【本地模型】填什么？ | 切换到【云端 API】改哪几行？（写在 `.env` 里） |
| :--- | :--- | :--- |
| **1. 看懂视频画面**<br/>*(视觉模型 VLM)* | 装 Ollama 拉取 `qwen2.5vl:7b`<br/>*(默认自动连本机 `11434` 端口，`.env` 不用填)* | 填这 3 行即可切换任意云平台：<br/>• **智谱(免费)**：`VISION_API_URL=https://open.bigmodel.cn/api/paas/v4/chat/completions` \| `VISION_MODEL=glm-4.6v-flash` \| `VISION_API_KEY=你的Key`<br/>• **阿里百炼**：`VISION_API_URL=https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions` \| `VISION_MODEL=qwen-vl-max` \| `VISION_API_KEY=sk-xxx`<br/>• **OpenAI**：`VISION_API_URL=https://api.openai.com/v1/chat/completions` \| `VISION_MODEL=gpt-4o` \| `VISION_API_KEY=sk-xxx` |
| **2. 旁白配音**<br/>*(语音合成 TTS)* | 命令加 `--tts-backend baocut`<br/>• 默认口语模型：`qwen3-tts-1.7b-customvoice@audio-cpp-q8`<br/>• 克隆自己声音：`qwen3-tts-1.7b-base@audio-cpp-q8`（音色填 `library:voc_你的ID`） | • **免费免Key云端**：命令加 `--tts-backend edge-tts`，`.env` 可填 `EDGE_TTS_VOICE=zh-CN-YunxiNeural`（男声）或 `zh-CN-XiaoxiaoNeural`（女声）<br/>• **硅基流动 / OpenAI 云 API**：命令加 `--tts-backend openai`，在 `.env` 填：<br/>  `OPENAI_BASE_URL=https://api.siliconflow.cn/v1`（或 `https://api.openai.com/v1`）<br/>  `OPENAI_TTS_MODEL=FunAudioLLM/CosyVoice2-0.5B`（或 `gpt-4o-mini-tts`）<br/>  `OPENAI_TTS_VOICE=FunAudioLLM/CosyVoice2-0.5B:alex`（或 `alloy`）<br/>  `OPENAI_API_KEY=sk-xxx` |
| **3. 识别原片说话**<br/>*(语音识别 ASR)* | 本地装 `funasr`（`paraformer-zh`）或 BaoCut `whisper-large-v3-turbo@ggml` | 在 `.env` 填这 3 行切到云端识别：<br/>  `ASR_BASE_URL=https://api.siliconflow.cn/v1`（或 `https://api.openai.com/v1`）<br/>  `ASR_MODEL=FunAudioLLM/SenseVoiceSmall`（或 `whisper-1`）<br/>  `ASR_API_KEY=sk-xxx` |
| **4. 背景音乐**<br/>*(BGM)* | 默认内置无版权音乐生成（不用下载模型）；或装本地 `yue2-3b@audio-cpp-q8` | 想用自己在网易云/Suno下载好的音乐：在分镜 JSON 里写 `"bgm_wav": "./你的音乐.wav"` |

> 各个模型的具体大小、下载链接及是否允许商业投稿，详见 **[MODELS.md](./MODELS.md)**。

---

## 🤖 在 AI 编程助手里直接对话剪片（Claude Code / Antigravity / Cursor）

仓库里的 **[`SKILL.md`](./SKILL.md)** 是写给 AI Agent 看的标准技能说明书。把本项目打开或把 `SKILL.md` 放进你的 Agent 技能目录后，直接用大白话吩咐 AI 就行：

- *“帮我把 `D:\Videos\Trip` 里的视频自动剪成一期 1 分钟左右的旅行 Vlog，配上轻松口语化的旁白、双语字幕和一张杂志风封面。”*
- *“先帮我扫描 `D:\Videos\Trip` 并打开网页工作台，等我在网页里挑完片段写好备注你再剪。”*

---

## 📂 项目目录一眼看懂

```text
cinevlog-agent/
├── .env.example          # 本地模型 / 云端 API 填写模板（复制成 .env 使用）
├── README.md             # 使用说明（本文件）
├── MODELS.md             # 所有可选 AI 模型的下载方式与商用许可证说明
├── SKILL.md              # 给 Claude Code / Antigravity / Cursor 用的 AI 自动剪辑技能文件
├── cinevlog/
│   ├── cli.py            # cinevlog 命令行入口
│   ├── auto_director.py  # 零标记全自动选片、看图写词、成片引擎
│   ├── scanner.py        # 扫描原始视频按天归档、生成缩略图
│   ├── studio/           # 网页版视频预览与打标记工作台 (http://127.0.0.1:8080)
│   ├── cv_engine.py      # OpenCV 自动挑不抖的画面 + 视频平滑防抖
│   ├── typography.py     # 电影黑边、左上角时间地点标、中英字幕与章节标题动画
│   ├── covers.py         # 单图杂志风 & 三宫格拼贴风封面生成器
│   ├── bgm.py            # 纯代码生成的无版权 120BPM / 96BPM 背景音乐
│   ├── pipeline.py       # 旁白与音乐鼓点对齐 + 人声出现自动压低音乐混音合成
│   ├── models/           # 本地与云端模型接口（看图 VLM / 配音 TTS / 听音 ASR / 音乐）
│   └── publishers/       # 可选扩展：自动上传 B 站脚本
└── examples/
    ├── quickstart_demo.py    # 10 秒自测脚本（自动造测试视频并剪出成片）
    ├── sample_edl.json       # 分镜脚本示例
    └── sample_episodes.json  # B 站批量投稿配置示例
```

---

## 📜 开源协议与致谢

- 本项目代码与内置纯代码音乐合成器采用 **[MIT License](./LICENSE)** 开源，个人与商业用途均可免费使用。
- **社区认可与致谢**：本项目认可并支持 **[LINUX DO](https://linux.do/)** 社区（*真诚、友善、团结、专业，共建你我引以为荣之社区*）的开源分享精神，感谢社区与各位佬友为开发者提供技术交流、经验分享与开源项目展示的平台。
- 旅行 Vlog 叙事节奏与 FunASR/Whisper 素材分析部分思路参考了 [@znyupup (nyx研究所)](https://github.com/znyupup) 的开源分享，特此致谢。
