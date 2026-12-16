# TEST_REPORT.md — 「AI直播」(AIzb) 测试报告

> 所有测试结果严格区分「自动化测试通过」「本地真实设备通过」「待真实设备验证」，绝不虚构任何数据。

## 1. 测试环境清单
- **本地真实测试机**：
  - 操作系统：Microsoft Windows 11 家庭版 中文版 64-bit (`10.0.26300`)
  - 处理器：12th Gen Intel(R) Core(TM) i5-12500H (12核 / 16线程)
  - 内存：15.73 GB
  - GPU 1：NVIDIA GeForce RTX 3060 Laptop GPU (6 GB VRAM, 驱动 `546.30`, 支持最高 CUDA `12.3`)
  - GPU 2：Intel(R) Iris(R) Xe Graphics (DirectML)
  - 摄像头：Integrated Camera (`OK`)
- **CI 测试机**：GitHub Actions `windows-latest` & `macos-15` (Apple Silicon ARM64) — 已实际执行通过（CI Run `49756341846`、Release Run `49756693603`）。
- **待真实设备验证环境**：Windows 10 64-bit、AMD 独立显卡、物理 macOS Apple Silicon (M 系列真机)、2 小时连续烤机稳定性测试。

## 2. 自动化测试与代码静态检查结果
- **静态检查 (`ruff check .`)**：
  - `.venv-dml` 执行通过，`All checks passed!` (0 errors)。
- **全量单元测试 (`pytest tests/ -v`)**：
  - `.venv-dml`（最新提交 `6d237dd`，Python 3.12.10 + `onnxruntime-directml==1.24.4` + `insightface==2.1`）：**48 passed, 2 subtests passed in 18.66s**。
  - GitHub Actions `windows-latest`（Run `49756341846` & `49756693603`）：`ruff check .`、`compileall`、`pytest tests/ -v` 全部 `success`。
  - GitHub Actions `macos-15` ARM64（Run `49756341846` & `49756693603`）：确认 `uname -m == arm64`、`CoreMLExecutionProvider` 可用、`ruff check .`、`compileall`、`pytest tests/ -v` 全部 `success`。
  - `.venv-cuda`（Commit 之前版本，Python 3.12.10 + `onnxruntime-gpu==1.23.2` + CUDA 12 + `insightface==2.1`）：**46 passed, 2 subtests passed in 28.52s**。
  - 覆盖：上游全部 39 项核心回归测试 + 9 项 AIzb 新增测试（品牌元数据、默认简体中文与切换英文、配置持久化/损坏备份恢复/重置默认、硬件探针及 macOS CoreML 降级、模型缺失/损坏/SHA-256/离线导入、性能预设与中文水印、UI 模式切换与状态保留、CP1252 控制台编码防崩溃退出）。

## 3. 实测性能与对比数据（本地真机，模型 `inswapper_128_fp16.onnx` + `buffalo_l`）

| 测试后端与配置 | 检测分辨率 | 模型加载耗时 | 单帧检测耗时 | 单帧换脸耗时 | 水印叠加耗时 | 综合单帧耗时 / 估算帧率 | 进程内存 (RSS) | 验证状态 |
|---|---|---|---|---|---|---|---|---|
| DirectML (`DmlExecutionProvider`) | 640×640 | 7.61 s | 16.1 ms | 26.9 ms | 0.16 ms | 43.2 ms / **23.1 FPS** | ~830.1 MB | 本地真实设备通过 |
| DirectML (`DmlExecutionProvider`) | **320×320 (均衡默认)** | — | **6.9 ms** | 25.3 ms | 0.16 ms | 33.6 ms / **29.7 FPS** | ~830 MB | 本地真实设备通过 |
| NVIDIA CUDA 12 (`CUDAExecutionProvider` + CUDA Graph) | 640×640 | 10.60 s | 21.2 ms | 50.9 ms | 0.17 ms | 72.2 ms / 13.9 FPS | ~1957.3 MB | 本地真实设备通过 |
| NVIDIA CUDA 12 (`CUDAExecutionProvider` + CUDA Graph) | 320×320 | — | 11.2 ms | 51.3 ms | 1.08 ms (首次缓存) | 63.6 ms / 15.7 FPS | ~1957 MB | 本地真实设备通过 |
| NVIDIA CUDA 12 + `GPEN-BFR-256` 高清修复 | 640×640 | — | 21.6 ms | 51.1 ms + 51.7 ms | — | ~124.4 ms / ~8.0 FPS | ~1957 MB | 本地真实设备通过 |
| 纯 CPU 兼容模式 (`CPUExecutionProvider` 运行 FP16 模型) | 640×640 | 8.51 s | 664.8 ms | 2734.4 ms | — | ~3399 ms / 0.3 FPS | ~1596.8 MB | 本地真实设备通过 |

> 注：内置摄像头 `Integrated Camera` 实测打开耗时 `3.76 s`，稳定输出 `640×480 @ 29.7 fps`。

## 4. 打包产物干净环境与中文空格路径实测
在剥离虚拟环境 `PATH`（仅保留系统 `System32`）的条件下，将两版绿色压缩包分别解压至 `dist_verify\AI直播 DirectML 测试目录` 与 `dist_verify\AI直播 NVIDIA-CUDA 测试目录` 实测：
- **DirectML 绿色版 `AI直播.exe`**：
  - `--version` 返回退出码 `0`（输出 `AI直播 1.0.0`），自动初始化 `logs\aizb.log` 并识别 `DmlExecutionProvider`。
  - 真实无头图片换脸导出 `输出 测试结果.png`（`186,091` 字节），总耗时 `20.21 s`（含推理 `11.23 s`），退出码 `0`。
  - 独立 GUI 启动 5 秒存活无闪退、无黑框弹出。
- **云端 CI 双平台打包产物校验（Run `49756693603` @ `6d237dd`）**：
  - Windows DirectML & NVIDIA-CUDA 便携版：解压至中文+空格路径 `$RUNNER_TEMP\AI直播 测试目录`，校验内置真实 `ffmpeg.exe` (>5MB)，无控制台模式下执行 `AI直播.exe --version` 60s 内退出码 `0`（成功解决 CP1252 系统弹窗卡死缺陷）。
  - macOS Apple Silicon (`macos-15`): 校验 `file` 为 `arm64` 原生可执行文件、`plutil -lint Info.plist` 合法、含 `NSCameraUsageDescription`、无头启动 `AI直播 --version` 退出码 `0`、`hdiutil verify` 通过 DMG 完整性检查。

## 5. 异常场景注入测试结果
- **非法/不存在摄像头索引 (`VideoCapturer(99)`)**：抛出 `ValueError` 并由 `format_friendly_error` 转为中文访问排查建议。
- **损坏配置文件 (`config.json` 写入 `{broken json!!!` / `{bad:`)**：自动备份为 `config.json.corrupt.<ts>` 并恢复默认配置（`ui_mode=simple`），零闪退。
- **模型缺失与损坏文件**：`verify_model` 精准返回 `未下载` / `文件损坏`，SHA-256 校验阻断损坏模型导入。
- **离线模型运行**：模型就绪时 `are_core_models_ready() == True`，可全程不联网完成本地推理。

## 6. 待真实设备验证清单
- [ ] Windows 10 64-bit 物理机运行验证
- [ ] AMD 独立显卡（Radeon）DirectML 真实硬件加速验证
- [ ] 物理 macOS Apple Silicon (M1–M5) 真机 CoreML 与摄像头权限验证
- [ ] 连续 30 分钟 / 2 小时真实摄像头烤机稳定性测试
