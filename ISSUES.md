# ISSUES.md — 「AI直播」(AIzb) 已知问题与缺陷追踪

| 编号 | 类别 | 问题描述 | 发现阶段 | 状态 | 修复/缓解方案 |
|---|---|---|---|---|---|
| ISS-001 | 依赖/驱动兼容 | 上游 `requirements-cuda.txt` 强制 CUDA 13.2，不兼容 Driver 546.30 等 CUDA 12 环境且强绑 2.5GB PyTorch | 阶段一 | **已修复** | 采用 `onnxruntime-gpu==1.23.2` + CUDA 12 运行库并解除 `face_swapper.py` 对 `torch.cuda` 的硬绑定 |
| ISS-002 | 视频导出 Bug | 上游在 `DmlExecutionProvider` 下硬编码 AMD 专属 `h264_amf`，在 Intel/NVIDIA DirectML 上编码失败 | 阶段一 | **已修复** | `utilities.py` 与 `processors/frame/core.py` 改为默认 `libx264` 稳定编码并保留软编码回退 |
| ISS-003 | 本地化缺陷 | `locales/zh.json` 存在重复键、机翻（如 Mouth Mask 译为「口罩」）及新版 UI 大量漏译；切回英文不清空翻译表 | 阶段一 | **已修复** | 升级 `modules/gettext.py` 默认 `"zh"` 并修复切回英文逻辑，重写完整 `locales/zh.json` |
| ISS-004 | 安装权限风险 | `switch_states.json` 写当前目录、`models/` 硬编码程序只读目录，安装至 `Program Files` 或 `.app` 会失败 | 阶段一 | **已修复** | 由 `modules/paths.py` 与 `modules/settings.py` 统一隔离可写数据目录，绿色版通过 `portable.flag` 支持便携 |
| ISS-005 | 进程黑框风险 | Windows 下 `ffmpeg`/`ffprobe` 及硬件探测子进程未传 `CREATE_NO_WINDOW` 导致闪烁黑框 | 阶段一 | **已修复** | 所有 Windows 子进程调用统一传入 `CREATE_NO_WINDOW` |
| ISS-006 | 模型校验不足 | `model_downloader.py` 仅校验大小 `> 0`，损坏模型也能通过检查 | 阶段一 | **已修复** | 新增精确字节大小 + SHA-256 校验、断点续传、国内镜像切换与离线模型导入 |
| ISS-007 | 依赖命名空间冲突 | `insightface==2.1` 默认依赖 CPU 版 `onnxruntime`，会覆盖 `onnxruntime-directml`/`onnxruntime-gpu` | 阶段一 | **已修复** | 所有安装脚本与 CI 锁定先装平台 ORT、再以 `--no-deps` 装 `insightface==2.1` 并做 Provider 断言 |
| ISS-008 | CUDA 包体与杀软锁 | PyInstaller 刚生成 EXE 时受 Windows Defender 扫描锁定报错，且 CUDA 便携 ZIP 约 2.00 GB 接近 2 GiB 限制 | 阶段七 | **已缓解（持续优化关注）** | `build_windows.ps1` 增加杀软文件锁重试并仅收集必需 CUDA DLL；若云端 CUDA ZIP 超 2 GiB 可改为内置 `imageio-ffmpeg` 精简 350 MB |
| ISS-009 | InsightFace 提示 | 打包态运行 `1k3d68` 时控制台偶发非致命日志 `_internal\objects\meanshape_68.pkl` 未找到 | 阶段七 | **已记录（不影响功能）** | `1k3d68` 异常已被 InsightFace 内部捕获，实际文件位于 `_internal\insightface\data\objects\meanshape_68.pkl`，不影响人脸检测/换脸/修复 |
