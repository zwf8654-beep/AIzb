# CHANGELOG.md — 「AI直播」(AIzb) 版本变更记录

## [1.0.0-rc.1] — 2026-12-16
### 新增与改进
- **品牌重塑与中文化**：应用更名为「AI直播」(AIzb)，统一生成 `.png`/`.ico`/`.icns` 与启动画面；`modules/gettext.py` 默认 `"zh"` 并重构 `locales/zh.json`。
- **商业级 UI/UX**：实现简洁模式/高级模式一键切换、品牌启动画面 (`ui_splash.py`)、首次环境智能检测向导 (`ui_wizard.py`)、图形化模型管理 (`ui_models.py`)、关于与日志直达 (`ui_about.py`)。
- **双平台硬件自适应与稳定性**：新增 `modules/hardware.py` 真实 ONNX 算子图推理探针；`face_swapper.py` 支持无 PyTorch 的纯 `onnxruntime-gpu` CUDA 12 + CUDA Graph 推理；`utilities.py` 修复 Windows 黑框与 DirectML 编码失败问题；新增 `logging_setup.py` 全局中文异常恢复。
- **模型管理与离线能力**：升级 `model_downloader.py` 支持实测 SHA-256 校验、HTTP 断点续传、HuggingFace + `hf-mirror.com` 自动切换及离线目录导入。
- **性能预设与合规水印**：新增 `presets.py`（流畅/均衡/高清/自定义）与 `watermark.py`（Pillow 预渲染低开销中文「AI 合成画面」角标）。
- **双端打包与 CI/CD**：完成 Windows DirectML & NVIDIA CUDA 12 本地打包与中文空格路径实测，修复英文 Windows (`CP1252`) 日志编码异常与 macOS `Info.plist` 字典加载问题，建立 GitHub Actions 自动化 CI（Run `49756341846`）与跨平台构建发布流水线（Run `49756693603`），正式发布首个 Pre-release [`v1.0.0-rc.1`](https://github.com/zwf8654-beep/AIzb/releases/tag/v1.0.0-rc.1)（含 Windows 4 个包、macOS ARM64 DMG/ZIP 与 `SHA256SUMS.txt`）及全套 7 份中文客户文档。

## [1.0.0-dev] — 2026-12-16（阶段一初始化）
- 基于 `hacksider/Deep-Live-Cam` (`b8ecb07079e4659ba186cd1a1b47b483b2081b94`) 初始化工程与 10 个持久化管理文件。
