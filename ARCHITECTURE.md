# ARCHITECTURE.md — 「AI直播」(AIzb) 软件架构与数据处理链路

## 1. 上游基线工程结构（Deep-Live-Cam `b8ecb07079`）

```text
AIzb/
├── run.py                          # 主程序入口（PATH/CUDA DLL/OpenVINO 注册后启动 core.run()）
├── benchmark_pipeline.py           # 流水线性能基准脚本
├── locales/                        # 多语言 JSON 翻译包（含 zh.json 等 11 种语言）
├── models/                         # 默认模型存放目录
├── modules/
│   ├── __init__.py                 # Unicode 路径安全读写 imread_unicode / imwrite_unicode
│   ├── core.py                     # CLI 解析、资源限制、无头批处理/视频流水线调度、GUI 启动
│   ├── globals.py                  # 全局运行时状态与处理参数
│   ├── metadata.py                 # 应用名称、版本与发行版元数据
│   ├── paths.py                    # 路径常量定义
│   ├── gettext.py                  # LanguageManager 多语言管理器
│   ├── platform_info.py            # 操作系统、Torch CUDA 与 ONNX Providers 检测
│   ├── model_downloader.py         # HuggingFace 模型下载与大小校验
│   ├── onnx_optimize.py            # Apple Silicon CoreML 图优化器（静态 shape 折叠）
│   ├── gpu_processing.py           # OpenCV CUDA 封装（默认关闭，CPU 更快）
│   ├── predicter.py                # opennsfw2 内容合规检查（Keras 3 + torch/tf/jax）
│   ├── capturer.py                 # 视频帧抽帧工具
│   ├── video_capture.py            # 摄像头采集封装（Win DSHOW MJPG 优先，MSMF/ANY 回退）
│   ├── face_analyser.py            # InsightFace buffalo_l 检测/识别/106 关键点与人脸映射聚类
│   ├── cluster_analysis.py         # 人脸特征聚类（KMeans/质心匹配）
│   ├── utilities.py                # FFmpeg/FFprobe 调用、临时帧提取与视频/音频合成
│   ├── ui.py                       # PySide6 桌面图形界面（主窗口、简洁视图、预览、实时摄像头、映射弹窗）
│   ├── ui_tooltip.py               # UI 悬停提示组件
│   └── processors/frame/
│       ├── core.py                 # 帧处理器插件调度与 FFmpeg 管道内存视频流水线
│       ├── face_swapper.py         # InSwapper 128 推理、仿射粘贴、泊松/颜色/额头/嘴部融合、异步换脸
│       ├── face_masking.py         # 106 关键点遮罩、嘴部/眼部保护、额头渐变、LAB 色彩迁移
│       ├── _onnx_enhancer.py       # ONNX 人脸高清增强公共基座（GFPGAN / GPEN）
│       ├── face_enhancer.py        # GFPGAN-1024 增强处理器
│       ├── face_enhancer_gpen256.py# GPEN-BFR-256 增强处理器
│       └── face_enhancer_gpen512.py# GPEN-BFR-512 增强处理器
└── tests/                          # pytest 单元测试集
```

## 2. 核心数据处理链路

### 2.1 实时摄像头直播链路
1. **采集 (`VideoCapturer` / `_CaptureWorker`)**：Windows 优先 `DirectShow + MJPG` 打开摄像头（避免 YUYV USB 带宽瓶颈），macOS 使用 `AVFoundation`，采集原始 BGR 帧送入有界队列 `capture_queue`。
2. **检测与特征提取 (`face_analyser.py`)**：
   - `buffalo_l/det_10g.onnx` (RetinaFace) 按 `det_size` (160/320/640) 检测人脸框与 5 点关键点。
   - `buffalo_l/w600k_r50.onnx` (ArcFace) 提取人脸特征向量用于单脸/多脸/映射匹配。
   - 仅当启用 `mouth_mask`、`forehead_height < 1.0` 或高清修复时按需调用 `buffalo_l/2d106det.onnx` 提取 106 关键点。
3. **模型推理 (`face_swapper.py`)**：
   - 使用 5 点关键点将目标脸仿射对齐裁剪为 128×128，经 `inswapper_128_fp16.onnx` 或 `inswapper_128.onnx` 完成特征融合推理。
   - NVIDIA CUDA 下可启用 CUDA Graph 复用输入输出 GPU 显存绑定；也可开启 `live_async_swap` 异步推理线程，使预览帧与换脸解耦。
4. **人脸融合与后处理 (`face_swapper.py` + `face_masking.py`)**：
   - 颜色迁移 (`apply_color_transfer`)、锐度/透明度调节、泊松融合、额头渐隐 (`forehead_height`)、嘴部遮罩 (`mouth_mask`)、时序帧插值平滑 (`enable_interpolation`)。
   - 可选高清增强器：`gfpgan-1024.onnx` / `GPEN-BFR-256.onnx` / `GPEN-BFR-512.onnx`。
   - **AIzb 新增**：合规中文角标水印渲染 (`modules/watermark.py`)。
5. **实时预览 (`WebcamPreviewWindow`)**：通过 Qt `QImage` / `QPixmap` 渲染至窗口（支持镜像、缩放、实时 FPS 显示），供 OBS 窗口捕获或虚拟摄像头使用。

### 2.2 视频与图片离线处理链路
- **图片**：读取图片 → NSFW 检查（可选）→ 逐个执行激活的帧处理器 → 叠加水印 → 输出保存。
- **视频**：优先走 `process_video_in_memory`（FFmpeg stdout 原始 BGR24 管道 → 流水线并行检测与逐帧推理 → FFmpeg stdin 编码临时视频 → `restore_audio` 合并原音轨）；失败或多人脸映射模式自动回退磁盘 PNG 提取路径。

## 3. 四类硬件运行环境兼容性矩阵（待本地与 CI 实测填充实测状态）

| 运行环境 | ONNX Runtime 包 | 推理执行后端 | 典型显卡/芯片 | 打包策略 |
|---|---|---|---|---|
| Windows NVIDIA GPU | `onnxruntime-gpu` (CUDA 12 系列) + `nvidia-*-cu12` | `CUDAExecutionProvider` → CPU | RTX 20/30/40/50 系列 | Windows NVIDIA 加速版独立发行包 |
| Windows AMD / Intel GPU | `onnxruntime-directml` | `DmlExecutionProvider` → CPU | Radeon / Intel Iris Xe / Arc | Windows 通用版独立发行包 |
| Windows 纯 CPU | 通用版或 CUDA 版内置回退 | `CPUExecutionProvider` | 无独显/驱动异常设备 | 通用版自动无缝回退 |
| macOS Apple Silicon | `onnxruntime` (macOS arm64 官方包) | `CoreMLExecutionProvider` → CPU | M1 / M2 / M3 / M4 / M5 | macOS ARM64 `.app` + `.dmg` |

## 4. 核心模型清单（基线声明）

| 模型标识 | 用途 | 上游声明大小 (Bytes) | 必需/可选 |
|---|---|---|---|
| `inswapper_128_fp16.onnx` | 人脸替换主模型（FP16 轻量高速） | 277,680,638 | 必需（二选一，推荐默认） |
| `inswapper_128.onnx` | 人脸替换主模型（FP32 全精度） | 554,253,681 | 可选 |
| `buffalo_l/det_10g.onnx` | 人脸检测 | 16,923,827 | 必需 |
| `buffalo_l/w600k_r50.onnx` | 人脸特征提取 | 174,383,860 | 必需 |
| `buffalo_l/2d106det.onnx` | 106 关键点（嘴部遮罩/额头/高清修复） | 5,030,888 | 必需 |
| `buffalo_l/1k3d68.onnx` | 3D 关键点（InsightFace 包成员） | 143,607,619 | 必需（包完整校验） |
| `buffalo_l/genderage.onnx` | 性别年龄属性（InsightFace 包成员） | 1,322,532 | 必需（包完整校验） |
| `GPEN-BFR-256.onnx` | 轻量级人脸高清修复 | 75,715,262 | 可选（高清模式推荐） |
| `GPEN-BFR-512.onnx` | 高精度人脸高清修复 | 284,244,491 | 可选 |
| `gfpgan-1024.onnx` | GFPGAN 1024 高清修复 | 365,875,079 | 可选 |
