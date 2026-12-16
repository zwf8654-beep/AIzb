# TECHNICAL_DECISIONS.md — 「AI直播」(AIzb) 关键技术决策记录

## TD-001：统一采用 Python 3.12 (64-bit) 作为开发与打包运行时
- **背景**：开发机默认仅存在 Python 3.15.2，而上游 README 推荐 Python 3.11–3.14。经查 PyPI：`onnxruntime-directml==1.24.4`、`onnxruntime-gpu`、`PySide6`、`PyInstaller` 均全面提供 Python 3.12 预编译轮子，而 3.15 缺少大量科学计算与 ONNX 轮子。
- **决策**：全项目与 CI 统一锁定 Python 3.12。

## TD-002：Windows 分为「通用版 (DirectML+CPU)」与「NVIDIA CUDA 加速版」双发行包
- **背景**：
  1. `onnxruntime-gpu` 与 `onnxruntime-directml` 共用 `onnxruntime` Python 包名，不能在同一环境中稳定共存；强行混装会互相覆盖 DLL 导致崩溃。
  2. 上游 `requirements-cuda.txt` 绑定 PyTorch `2.13.0+cu132` 与 `onnxruntime-gpu==1.30.0`（CUDA 13.2），但实际用户大量使用 Driver R546–R560（最高支持 CUDA 12.x），且捆绑 PyTorch CUDA 会导致单包体膨胀至 2.5GB+，突破 GitHub Releases 2GB 单文件限制。
  3. 经源码审查，InSwapper、Buffalo_L、GFPGAN、GPEN 全部直接运行于 `onnxruntime`；`torch` 仅在少数 CUDA 融合辅助与 `opennsfw2` 中被调用。
- **决策**：
  - 发布 **Windows 通用版 (DirectML + CPU)**：采用 `onnxruntime-directml`，原生覆盖 Intel/AMD 核显独显及大多数显卡，失败自动回退 CPU。
  - 发布 **Windows NVIDIA 加速版 (CUDA 12 + CPU)**：采用兼容 CUDA 12 的 `onnxruntime-gpu` 稳定版 + NVIDIA CUDA 12 pip 运行库（体积可控、兼容 R525+ 驱动），并调整 `face_swapper.py` / `face_enhancer.py` 使其 FP16 与 CUDA Graph 基于 `CUDAExecutionProvider` 可用性而非强依赖 `torch.cuda`。

## TD-003：保持 PySide6 桌面框架而非重写界面引擎
- **背景**：上游已于近期将 UI 从 CustomTkinter 全面重构为 PySide6 (Qt 6)，具备原生 DPI 缩放、QThread 异步工作线程、无阻塞信号槽和现代 QSS 样式能力。
- **决策**：保留 PySide6 架构，通过模块化扩展（启动页、首次引导诊断页、模型管理页、关于页、简洁/高级双模式）提升商业级用户体验，避免重写引入稳定性风险。

## TD-004：可写路径与便携模式隔离
- **背景**：上游将 `switch_states.json` 写于当前工作目录、模型写于安装目录 `models/`，当软件安装至 Windows `Program Files` 或 macOS `/Applications/AI直播.app` 时会因无写入权限失败。
- **决策**：由 `modules/paths.py` 统一区分只读资源目录 (`bundle_dir`) 与可写用户数据目录（Windows `%LOCALAPPDATA%\AIzb`，macOS `~/Library/Application Support/AIzb`）；绿色免安装 ZIP 通过同级 `portable.flag` 自动启用便携数据目录。

## TD-005：合规水印与中文文本渲染方案
- **背景**：OpenCV `cv2.putText` 不支持中文字符且每帧动态绘制字体开销大。
- **决策**：`modules/watermark.py` 启动时使用 Pillow + 系统/内置中文字体预渲染一张缓存 BGRA 贴图，每帧仅对角标区域执行 NumPy/OpenCV 快速 alpha 混合（实测稳定帧耗时仅 `0.16 ms`）。

## TD-006：InsightFace 2.1 `--no-deps` 与 `PySide6_Essentials` 轻量化依赖策略
- **背景**：`insightface==2.1` 提供纯 Python Wheel 无需 MSVC 编译且完全兼容上游接口，但其元数据声明了 CPU 版 `onnxruntime`，安装时会覆盖 `onnxruntime-directml` 或 `onnxruntime-gpu`；同时完整 `PySide6` 会引入 135 MB+ 无用的 `QtWebEngine`/`QtPdf`。
- **决策**：所有环境与 CI 统一采用 `PySide6_Essentials==6.12.1`，先装平台专属 `onnxruntime-*`，再以 `--no-deps` 安装 `insightface==2.1`，并在打包前做 Provider 断言检查。

## TD-007：基于实测数据的默认「均衡模式」参数设定
- **背景**：本地 DirectML 实测表明：`det_size=640` 时检测耗时 16.1 ms（综合 23.1 FPS），而 `det_size=320` 检测耗时降至 6.9 ms（降低 57%，综合提升至 29.7 FPS）。
- **决策**：默认「均衡模式」采用 `640×480` 采集分辨率、`det_size=320`、开启异步推理平滑并默认关闭耗时较高的高清修复（高清修复保留在「高清模式」与高级模式中按需开启）。
