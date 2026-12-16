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

## 2. GitHub Actions 云端自动化构建与 Releases 实测记录（`v1.0.0-rc.1` @ `6d237dd`）

- **CI 单元测试工作流（`ci.yml`）**：Run ID [`49756341846`](https://github.com/zwf8654-beep/AIzb/actions/runs/49756341846) — **全部通过**
  - `lint-and-test-windows` (`windows-latest`): `success` (Job `153279996297`)
  - `test-macos-arm64` (`macos-15` ARM64): `success` (Job `153279995915`)
- **跨平台构建与发布工作流（`build-release.yml`）**：Run ID [`49756693603`](https://github.com/zwf8654-beep/AIzb/actions/runs/49756693603) — **6 个作业全部 `success`**
  - `run-tests / lint-and-test-windows`: `success` (`153281159655`)
  - `run-tests / test-macos-arm64`: `success` (`153281159888`)
  - `build-mac / build-macos-arm64`: `success` (`153284599853`，完成 ARM64 校验、`Info.plist` 校验、`codesign --sign -` ad-hoc 签名、`--version` 启动及 `hdiutil verify` 镜像校验)
  - `build-win / build-windows (DirectML)`: `success` (`153284600134`，完成打包与中文空格路径 `--version` 冒烟测试)
  - `build-win / build-windows (NVIDIA-CUDA)`: `success` (`153284599932`，完成打包与中文空格路径 `--version` 冒烟测试)
  - `publish-release`: `success` (`153294860163`)
- **Pre-release 发布页**：[`https://github.com/zwf8654-beep/AIzb/releases/tag/v1.0.0-rc.1`](https://github.com/zwf8654-beep/AIzb/releases/tag/v1.0.0-rc.1)（`prerelease=true`）
- **macOS 签名与公证状态**：采用 `--sign -` 本地 Ad-hoc 签名（无 Apple Developer ID 付费签名与 Notarization 公证）；缺少物理 M 系列真机实测，因此作为预发布版本提供，并在 `macOS_使用指南.md` 给出符合系统安全机制的首次打开说明。

### 云端 Release 正式上传产物清单与权威 `SHA256SUMS.txt`

| 产物名称 | 平台与类型 | 真实字节数 (MiB) | 云端 `SHA256SUMS.txt` 校验值 | 下载与验证状态 |
|---|---|---|---|---|
| `AIzb-v1.0.0-Windows-DirectML-Portable.zip` | Win10/11 通用绿色免安装 | `262,212,820` (`250.07 MB`) | `7356ee679032058f233a8690a514cfe3bfe0be7491c1d126ba0159ea5bdc878a` | 构建成功 + 云端冒烟测试通过 + 已上传 |
| `AIzb-v1.0.0-Windows-DirectML-Setup.exe` | Win10/11 通用标准安装包 | `188,447,412` (`179.72 MB`) | `c5c831cbff165e1861d3d851e6f71f37883e94f1ad75bf6e568285a5ef5bf97d` | 构建成功 + 已上传 |
| `AIzb-v1.0.0-Windows-NVIDIA-CUDA-Portable.zip` | Win10/11 CUDA 12 绿色版 | `1,929,100,717` (`1,839.73 MB`) | `f93c8b9cfc24ce7922c8ea0ca2a93ba909ccf8844d892e8f1b4b026effe9d7b9` | 构建成功 + 云端冒烟测试通过 + 已上传 |
| `AIzb-v1.0.0-Windows-NVIDIA-CUDA-Setup.exe` | Win10/11 CUDA 12 安装包 | `1,442,663,283` (`1,375.83 MB`) | `7b055a04118123852fccc33640505f55c4b09393788bf6b7904c84fd05fa2c62` | 构建成功 + 已上传 |
| `AIzb-v1.0.0-macOS-AppleSilicon.dmg` | macOS ARM64 DMG 镜像 | `206,558,867` (`196.99 MB`) | `42e49ef6966f5f7742db0a46448286064963ab9dbf32d010d9e745d1e29c8036` | 构建成功 + `hdiutil verify` 通过（待物理 Mac 真机运行） |
| `AIzb-v1.0.0-macOS-AppleSilicon-app.zip` | macOS ARM64 `.app` 归档 | `186,654,710` (`178.01 MB`) | `1b3e366448db632c78a3a5767f36dd21e05d95501abda5449e1e2843a3ff6a6a` | 构建成功 + `--version` 通过（待物理 Mac 真机运行） |
| `SHA256SUMS.txt` | 全部产物校验和清单 | `638` B | — | 已上传至 Release |
