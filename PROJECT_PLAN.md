# PROJECT_PLAN.md — 「AI直播」(AIzb) 完整开发计划

> 基线来源：`https://github.com/hacksider/Deep-Live-Cam` (`main` @ `b8ecb07079e4659ba186cd1a1b47b483b2081b94`)
> 目标仓库：`https://github.com/zwf8654-beep/AIzb`
> 产品定位：面向无编程基础普通商业客户的跨平台实时人脸处理桌面软件（简体中文默认，Windows 10/11 64-bit & macOS Apple Silicon ARM64）。

## 阶段划分与任务清单

### 阶段一：最新源码获取与深度技术分析
- [x] 拉取官方仓库并固定基线 Commit (`b8ecb07079e4659ba186cd1a1b47b483b2081b94`)
- [x] 建立 10 个项目持久化管理文件
- [x] 安装 Python 3.12、Inno Setup 6、GitHub CLI 并构建双本地测试环境（DirectML / CUDA 12）
- [x] 完成源码架构与全链路数据流分析（更新 `ARCHITECTURE.md`）
- [x] 完成四类硬件环境兼容性矩阵与模型清单核查
- [x] 下载核心模型并记录实测字节大小与 SHA-256 校验值
- [x] 运行原始项目基线测试（`pytest`、图片无头处理、本地摄像头与 GPU/CPU 推理耗时）

### 阶段二：工程初始化与品牌重塑
- [x] 配置 `.gitignore`、分层依赖锁定文件（`requirements/*.txt`）、Git 本地提交规范
- [x] 全面品牌重塑为「AI直播」（`modules/metadata.py`、Windows `AppUserModelID`、统一生成 `aizb.png/ico/icns` 与启动画面 `splash.png`）
- [x] 全量简体中文本地化（升级 `modules/gettext.py` 默认 `"zh"`，重构 `locales/zh.json` 并消除机翻与漏译，保留多语言切换）
- [x] 验证首次 `git push -u origin main` 至目标仓库

### 阶段三：商业级 UI/UX 与用户体验优化
- [x] 统一可写数据目录 `modules/paths.py` 与用户配置持久化 `modules/settings.py`（支持便携模式 `portable.flag` 与配置损坏自恢复）
- [x] 启动画面 `modules/ui_splash.py` 与首次启动环境检测引导 `modules/ui_wizard.py`
- [x] 简洁模式 / 高级模式双视图切换与高 DPI 中文界面优化（`modules/ui.py`、`modules/ui_about.py`）
- [x] 恢复默认设置功能与跨模式参数保持

### 阶段四：双平台硬件加速与稳定性优化
- [x] 真实推理探针与硬件自适应 `modules/hardware.py`（CUDA → DirectML → OpenVINO → CPU / CoreML → CPU）
- [x] 解除 `face_swapper.py` 与 `face_enhancer.py` FP16/CUDA Graph 对 `torch.cuda` 的强绑定，支持纯 `onnxruntime-gpu` + CUDA 12 运行库
- [x] 修复 Windows `ffmpeg`/`ffprobe` 黑框问题及 DirectML 下误用 `h264_amf` 导致视频导出失败的缺陷
- [x] 建立全局日志与中文异常恢复体系 `modules/logging_setup.py`，覆盖摄像头断连/占用/无权限、驱动不兼容、OOM 等场景
- [x] 完善 macOS Apple Silicon ARM64 `Info.plist` 与 CoreML 回退适配

### 阶段五：模型智能管理与离线使用
- [x] 升级 `modules/model_downloader.py`：结构化 `MODEL_MANIFEST`（精确大小、SHA-256、主源+镜像备用源）、断点续传、取消控制、ONNX 完整性校验
- [x] 图形化模型管理窗口 `modules/ui_models.py`（进度、速度、重试、镜像切换、导入离线模型目录、打开目录）

### 阶段六：实时处理性能优化与合规水印
- [x] 基于本地实测性能分析，优化推理会话复用与线程/队列资源释放
- [x] 实现四档性能模式预设 `modules/presets.py`（流畅 / 均衡 / 高清 / 自定义）
- [x] 实现低开销中文 AI 合成角标水印 `modules/watermark.py` 与本地隐私授权合规提示

### 阶段七：Windows 与 macOS 双端独立构建
- [x] Windows PyInstaller 打包配置（`packaging/windows/`）与构建脚本 `scripts/build_windows.ps1`
- [x] 生成并验证 Windows 通用版（DirectML + CPU）与 NVIDIA CUDA 12 版：独立 EXE、绿色免安装 ZIP、Inno Setup 安装包
- [x] 在含中文与空格的干净目录实测运行 Windows 打包产物并生成 `SHA256SUMS.txt`
- [x] macOS Apple Silicon PyInstaller 打包配置（`packaging/macos/`）与 `scripts/build_macos.sh`（GitHub Actions `macos-15` ARM64 云端构建成功）

### 阶段八：GitHub Actions 自动化构建与发布
- [x] 建立 `.github/workflows/ci.yml`、`build-windows.yml`、`build-macos.yml`、`build-release.yml`
- [x] 监控所有 Actions 执行日志并修复任何跨平台构建错误，直至双端构建全部绿色通过（Run `49756341846` 与 `49756693603` 全绿）
- [x] 发布首个 Pre-release（`v1.0.0-rc.1`，因缺少物理 Mac 实机测试标为 Pre-release）并校验真实下载产物与 `SHA256SUMS.txt`

### 阶段九：完整测试、缺陷修复与质量验收
- [x] 编写并运行全量自动化测试（本地双环境 + GitHub Actions Windows/macOS 双端 48/48 通过）
- [x] 执行本地异常场景注入测试与 Windows 11 真机性能/基准测试，更新 `TEST_REPORT.md` 与 `ISSUES.md`
- [ ] 待真实设备验证（外部硬件依赖）：Windows 10、AMD 独立显卡、物理 macOS Apple Silicon 真机及 2 小时连续烤机稳定性测试

### 阶段十：客户使用手册与售后支持体系
- [x] 编写 `README.md`、`Windows_使用指南.md`、`macOS_使用指南.md`、`常见问题与售后指南.md`（含科普与 15 类售后标准话术）、`硬件配置推荐.md`、`软件版本更新说明.md`、`开发与构建指南.md`

### 阶段十一：最终自主审查与全面复检
- [x] 独立质量审查（无硬编码个人路径、无凭据泄露、无未完成占位符、文档链接/校验值一致）
- [x] 生成最终可验证交付汇报
