# AI直播 (AIzb)

> 面向无编程基础普通客户的商业级本地 AI 实时人脸处理桌面软件（默认简体中文 · Windows 10/11 & macOS Apple Silicon）

[![AGPL-3.0 License](https://img.shields.io/badge/License-AGPL--3.0-blue.svg)](LICENSE)

---

## 软件亮点

- **开箱即用，零命令行门槛**：提供标准安装包与绿色免安装压缩包，内置 Python 运行时、ONNX Runtime 与 FFmpeg，双击即可运行。
- **全简体中文界面与双模式切换**：
  - **简洁模式**（默认）：三步开启实时直播——选人脸素材 → 选摄像头 → 开启实时直播。
  - **高级模式**：完整保留图片/视频文件替换、高清人脸修复（`GPEN-256` / `GPEN-512` / `GFPGAN-1024`）、嘴部遮罩、额头融合、多人脸指定映射、泊松融合、色温修正、异步推理等专业功能。
- **智能硬件加速与稳定降级**：启动时通过真实 ONNX 计算图探针验证硬件加速（NVIDIA CUDA / DirectML / Intel OpenVINO / Apple CoreML），初始化失败自动平稳回退至可用后端，并支持手动切换。
- **图形化模型管理与离线支持**：支持字节数与 SHA-256 完整性校验、HTTP 断点续传、国内镜像源 (`hf-mirror.com`) 切换以及离线模型目录一键导入。
- **隐私安全与合规标识**：100% 本地推理不上传照片或摄像头画面；默认提供清晰低开销的「AI 合成画面」角标水印。

---

## 快速下载与使用指南

请前往 **[GitHub Releases 发布页](https://github.com/zwf8654-beep/AIzb/releases)** 下载对应您设备的安装包：

| 平台与硬件 | 推荐下载文件名 | 详细教程 |
|---|---|---|
| Windows 10/11 (NVIDIA 独立显卡) | `AIzb-v1.0.0-Windows-NVIDIA-CUDA-Setup.exe` 或 `Portable.zip` | [Windows 使用指南](Windows_使用指南.md) |
| Windows 10/11 (AMD / Intel 核显或通用) | `AIzb-v1.0.0-Windows-DirectML-Setup.exe` 或 `Portable.zip` | [Windows 使用指南](Windows_使用指南.md) |
| macOS Apple Silicon (M1–M5) | `AIzb-v1.0.0-macOS-AppleSilicon.dmg` | [macOS 使用指南](macOS_使用指南.md) |

---

## 完整文档导航

- [Windows 使用指南](Windows_使用指南.md) — 版本选择、安装、OBS 虚拟摄像头推流
- [macOS 使用指南](macOS_使用指南.md) — Apple Silicon 确认、安全放行、摄像头授权
- [硬件配置推荐](硬件配置推荐.md) — 各档位 CPU / 显卡 / 驱动与外设建议
- [常见问题与售后指南](常见问题与售后指南.md) — 科普原理与 15 类常见售后问题排查
- [软件版本更新说明](软件版本更新说明.md) — 版本特性与测试覆盖说明
- [开发与构建指南](开发与构建指南.md) — 源码结构、环境配置与双端打包

---

## 开源协议与合规声明

- 本项目基于 [hacksider/Deep-Live-Cam](https://github.com/hacksider/Deep-Live-Cam)（基线 Commit `b8ecb07079e4659ba186cd1a1b47b483b2081b94`）进行深度二次开发与商业级产品化优化，遵循 **AGPL-3.0** 开源协议（详见 [LICENSE](LICENSE)）。
- 请严格遵守相关法律法规与平台规范：仅限使用本人或已获明确授权的人脸素材，并在对外发布合成内容时保留清晰的 AI 合成标识。
