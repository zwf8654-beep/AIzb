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
| ISS-008 | CUDA 包体与杀软锁 | PyInstaller 刚生成 EXE 时受 Windows Defender 扫描锁定报错，且 CUDA 便携 ZIP 接近 GitHub 2 GiB 上限 | 阶段七 | **已修复** | `build_windows.ps1` 增加杀软文件锁重试、在 CUDA 版剔除冗余 `nvrtc64_120_0.alt.dll` 与 `ffprobe.exe`（由 OpenCV 接管），云端产出 CUDA 便携 ZIP 压缩后降至 `1,839.73 MB`，并新增 `< 2 GiB` 构建阻断断言 |
| ISS-009 | InsightFace 提示 | 打包态运行 `1k3d68` 时控制台偶发非致命日志 `_internal\objects\meanshape_68.pkl` 未找到 | 阶段七 | **已记录（不影响功能）** | `1k3d68` 异常已被 InsightFace 内部捕获，实际文件位于 `_internal\insightface\data\objects\meanshape_68.pkl`，不影响人脸检测/换脸/修复 |
| ISS-010 | macOS 权限描述与探测误报 | PyInstaller `BUNDLE` 传入字符串路径时会忽略 `Info.plist`；`ui_wizard.py` 在仅含静态 `ffmpeg` 的 macOS 上因缺少 `ffprobe` 误报未就绪 | 阶段八 | **已修复** | `aizb_macos.spec` 改为 `plistlib.load` 传入字典并在 `build_macos.sh` 强制校验 `plutil` 与 `NSCameraUsageDescription`；`ui_wizard.py` 改为以 `ffmpeg` 就绪为准 |
| ISS-011 | 英文 Windows 控制台弹窗卡死 | 美式英文 Windows (`CP1252`) 输出中文启动日志触发 `UnicodeEncodeError`，且 `console=False` + `disable_windowed_traceback=False` 导致 PyInstaller 弹出阻塞报错窗口 | 阶段八 | **已修复** | `run.py` 强制 `sys.stdout`/`sys.stderr` UTF-8 `reconfigure(errors="replace")`、`aizb.spec` 设 `disable_windowed_traceback=True`，并新增 `EntryPointEncodingTests` 回归测试与 CI 60s 冒烟超时监控 |
| ISS-012 | macOS 公证与未覆盖硬件 | 无 Apple Developer ID 付费证书及物理 M 系列 Mac / Win10 / AMD 独显实机 | 阶段八/九 | **待外部条件验证** | 首版严格标为 GitHub Pre-release (`v1.0.0-rc.1`)，`macOS_使用指南.md` 已给出符合 Gatekeeper 机制的安装指引；后续获取设备与证书后即可补验转正式版 |
