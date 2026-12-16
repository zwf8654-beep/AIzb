# BUILD_REPORT.md — 「AI直播」(AIzb) 跨平台构建与产物报告

> 本文件仅记录经过实际执行并校验存在的构建日志、文件大小、SHA-256 校验值与启动验证结果。

## 1. 本地 Windows 双版本构建产物（2026-12-16 实测生成）

构建脚本：`scripts/build_windows.ps1 -Variant all`（PyInstaller 6.22.3 + Python 3.12.10 + Inno Setup 6.7.3）

| 产物名称 | 类型 | 真实大小 | SHA-256 校验值 | 干净环境中文+空格路径实测状态 |
|---|---|---|---|---|
| `AIzb-v1.0.0-Windows-DirectML-Portable.zip` | 绿色免安装 ZIP（含 `portable.flag`） | 349.15 MB (`366,114,817` B) | `4bda24e3df9a7ec49b85c4b3d9b50babfd9c7ea9e92b69a8c54fe3a5355159c2` | 真实设备测试通过（--version / 无头换脸 / GUI启动） |
| `AIzb-v1.0.0-Windows-DirectML-Setup.exe` | Windows 标准安装包 | 245.60 MB (`257,530,261` B) | `730ac2026ea9d335098f2d83f6b8cb5a78698b53ce855682f79e0a7d0e645a33` | 构建成功（底层程序同 DirectML 目录） |
| `AIzb-v1.0.0-Windows-NVIDIA-CUDA-Portable.zip` | 绿色免安装 ZIP（含 CUDA 12 + `portable.flag`） | 2004.50 MB (`2,101,875,487` B) | `5ac7e42d5b97ff603a484176d7871d09405b7ec1c14b7ee60ed5c9276c4f4b01` | 真实设备测试通过（--version / CUDA Graph 换脸 / GUI启动） |
| `AIzb-v1.0.0-Windows-NVIDIA-CUDA-Setup.exe` | Windows 标准安装包（含 CUDA 12） | 1488.87 MB (`1,561,192,448` B) | `740667d6b99f17cb58a361b3aa2c01f0620e4e014bec2e7181cc38ee18a3a2d9` | 构建成功（底层程序同 NVIDIA-CUDA 目录） |

## 2. GitHub Actions 云端自动化构建与 Releases 状态
- `ci.yml`（Windows + macOS ARM64 自动化测试）：待推送触发。
- `build-windows.yml`：待触发。
- `build-macos.yml`（Apple Silicon `macos-15` ARM64）：待触发（macOS 物理真机运行验证待外部设备）。
- `build-release.yml`：待发布 `v1.0.0-rc.1` (Pre-release)。
