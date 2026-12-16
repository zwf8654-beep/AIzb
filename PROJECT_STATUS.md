# PROJECT_STATUS.md — 「AI直播」(AIzb) 当前项目进度

- **最后更新时间**：2026-12-16 17:20 (UTC+8)
- **当前所处阶段**：阶段十一 — 最终自主审查与交付验收完成（`v1.0.0-rc.1` 预发布版本已上线）
- **当前总体状态**：Windows 11 本地构建与真实设备通过；GitHub Actions 双端自动化测试通过 & 双端构建成功；Pre-release (`v1.0.0-rc.1`) 已发布；物理 Apple Silicon Mac / Windows 10 / AMD 独显 / 2 小时烤机标为「待真实设备验证」
- **基线仓库**：`hacksider/Deep-Live-Cam` @ `b8ecb07079e4659ba186cd1a1b47b483b2081b94`
- **目标仓库**：`https://github.com/zwf8654-beep/AIzb`
- **发布版本基线 Tag**：`v1.0.0-rc.1` (`6d237dda4da72ca8e6612368e2dd6f3b683cbf7f`)
- **Pre-release 下载地址**：`https://github.com/zwf8654-beep/AIzb/releases/tag/v1.0.0-rc.1`

## 各阶段完成状态判定（严格遵循第十七节协议）
| 阶段 / 模块 | 当前状态 | 验证依据 |
|---|---|---|
| 阶段一：源码获取与基线分析 | **本地真实设备通过** | `ARCHITECTURE.md`、`TECHNICAL_DECISIONS.md`、模型 SHA-256 实测 |
| 阶段二–六：二次开发核心功能 | **自动化测试通过** + **本地真实设备通过** | `ruff check .` 零错误、`pytest` 48/48 通过（Windows + macOS `macos-15` CI 均绿） |
| 阶段七：Windows 双端构建与验证 | **本地真实设备通过** + **构建成功** | 本地双版 + 云端 DirectML/CUDA 便携 ZIP & Setup EXE 生成并通过中文空格路径校验 |
| 阶段七：macOS ARM64 构建 | **构建成功（待真实设备验证）** | GitHub Actions `macos-15` ARM64 编译、`Info.plist` 校验、`--version` 与 `hdiutil verify` 通过；缺少物理 M 系列真机与公证证书 |
| 阶段八：GitHub Actions & Release | **构建成功 / 已预发布** | CI Run `49756341846` 全绿；Release Run `49756693603` 6 作业全绿，`v1.0.0-rc.1` 含 7 个已校验附件 |
| 阶段九–十：文档与售后体系 | **已完成** | 10 份工程管理文档 + 7 份简体中文使用/售后/构建文档 |
| 阶段十一：独立质量审查 | **已完成** | 已清查敏感凭据/个人路径/占位符并完成最终同步校验 |

## 遗留待外部条件验证事项
1. 物理 Apple Silicon Mac (M1/M2/M3/M4) 真机交互运行、CoreML 实测与摄像头 TCC 权限弹窗验收（建议后续申请 Apple Developer Program 证书以完成正式代码签名与公证）。
2. Windows 10 64 位物理机、AMD Radeon 独立显卡 DirectML 真机及 2 小时连续直播烤机测试。
3. 待上述真机验证齐备后，可去除 `-rc.1` 预发布后缀发布 `v1.0.0` 正式稳定版。
