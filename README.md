# douyin-rod-explainer

`ROD.每日一期` / `AI智能体` 同款 **4:3（1440×1080）60fps** 抖音开源项目解说剪辑 Skill。

把任意 GitHub 开源项目、桌面工具或手机/电视应用，自动做成 **原生全中文动态交互 UI + 博主同款 BGM + 60fps 丝滑动画 + 全拍视觉质检** 的高留存抖音讲解视频。

## 实机成片预览

| 开头对比擦除 | 原生毛玻璃底板聚焦 |
|:---:|:---:|
| ![开头对比](examples/previews/01_hook.png) | ![原生毛玻璃底板](examples/previews/02_native_dock.png) |

| 手机拖曳实时同步 | 私信引导互动卡片 |
|:---:|:---:|
| ![手机同步](examples/previews/03_phone_sync.png) | ![私信引导](examples/previews/04_dm_cta.png) |

## 核心特性

- **零像素框选偏差**：拒绝在静态截图上硬猜坐标框，改用原生 HTML/CSS 制作玻璃底板、滑入控制中心与联动网格，黄绿高亮框直接包裹 DOM 元素。
- **内置同款品牌与音频资产**：
  - `assets/rod_avatar.png`：`ROD.` 圆形头像
  - `assets/author_bgm.wav`：`Demucs (htdemucs)` 提取的干净纯伴奏（自动交叉淡入淡出无缝循环）
  - `assets/ref_seed41.wav`：已锁定的参考音色样本（`Breeze-TTS-2`，`CFG=3.5`，`Seed=41`，默认 `1.20×` 变速不变调）
- **开箱即用双语音引擎（`--engine auto`）**：本机跑着 `Breeze-TTS-2`（`http://127.0.0.1:8080`）时优先克隆合成；未启动时自动回退到 `edge-tts`（`zh-CN-XiaoxiaoNeural`）。
- **全拍视觉质检门禁**：`--stage qa` 自动截取全片每一拍的 mid + late 关键帧到 `preview_frames_qa/`，先审图再渲染 60fps 全帧 MP4。
- **跨平台无硬编码路径**：自动探测 Windows / macOS / Linux 上的 Chrome / Chromium / Edge 与 `ffmpeg`。

## 安装与环境检测

需要 Python 3.10+、`ffmpeg` / `ffprobe` 以及任意 Chromium 内核浏览器（Chrome / Chromium / Edge）：

```bash
git clone https://github.com/adong07/douyin-rod-explainer.git
cd douyin-rod-explainer

# 一键安装 Python 依赖并检查 ffmpeg / 浏览器 / TTS 状态
python scripts/bootstrap.py --install
```

> 如需从新的参考视频分离纯伴奏，额外安装 `demucs` 后运行：
> `python scripts/extract_bgm.py --input ref.mp4 --output assets/author_bgm.wav`

## 给 Agent（Muse / Claude Code / Antigravity）安装

- **通用 Agent Skills 目录**（根据你使用的 Agent 放入对应全局 skills 文件夹，例如 `~/.agents/skills/douyin-rod-explainer`、 `~/.claude/skills/douyin-rod-explainer` 或 `~/.gemini/config/skills/douyin-rod-explainer`）。
- 直接把仓库链接发给 Muse，让它自行克隆、安装依赖并把技能放进你的 skills 目录即可。

## 流水线命令速查

```bash
# 1. 环境自检
python scripts/run_pipeline.py --stage check

# 2. 合成配音（自动优先 Breeze-TTS-2，离线回退 edge-tts）
python scripts/run_pipeline.py --project ./my_video --stage tts --tempo 1.20 --force

# 3. 编译 video.html 并截取全拍质检帧
python scripts/run_pipeline.py --project ./my_video --stage html
python scripts/run_pipeline.py --project ./my_video --stage qa

# 4. 混音 + 60fps 渲染 + 音画封装校验
python scripts/run_pipeline.py --project ./my_video --stage mix
python scripts/run_pipeline.py --project ./my_video --stage render --fps 60
python scripts/run_pipeline.py --project ./my_video --stage mux
```

## 目录结构

```text
douyin-rod-explainer/
├── SKILL.md                  # Agent Skill 规范入口
├── README.md                 # 使用说明
├── requirements.txt          # Python 依赖
├── assets/                   # 内置头像、伴奏 BGM、参考音色
├── references/               # 视觉规范与 7 段分镜模板
├── examples/                 # aerial-tv 完整范例与预览图
└── scripts/                  # 跨平台自动化流水线脚本
```

## 许可证

MIT，见 [LICENSE](LICENSE)。
