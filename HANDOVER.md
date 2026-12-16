# HANDOVER.md — 「AI直播」(AIzb) 项目接续与中断恢复指南

## 1. 仓库与本地环境恢复要点
- **工程根目录**：`C:\Users\兴旺\.gemini\antigravity\scratch\AIzb`
- **远程配置**：
  - `origin` → `https://github.com/zwf8654-beep/AIzb.git`
  - `upstream` → `https://github.com/hacksider/Deep-Live-Cam.git`（基线 Commit `b8ecb07079e4659ba186cd1a1b47b483b2081b94`）
- **本地网络提示**：本机存在系统 HTTP 代理（Windows Internet Settings 中 `ProxyServer`），若终端内 `git` / `pip` 访问 GitHub 出现连接超时，请检查当前系统代理设置并在终端会话环境变量 `HTTP_PROXY` / `HTTPS_PROXY` 中临时使用（严禁将任何个人代理地址写入仓库代码或配置）。
- **本地测试虚拟环境**：
  - `.venv-dml`：Python 3.12 + `onnxruntime-directml`（DirectML & CPU 测试/打包）
  - `.venv-cuda`：Python 3.12 + `onnxruntime-gpu` + CUDA 12 运行库（NVIDIA CUDA 测试/打包）

## 2. 接续工作流程
1. 优先读取 `PROJECT_STATUS.md`、`PROJECT_PLAN.md`、`ISSUES.md`、`TEST_REPORT.md`、`BUILD_REPORT.md`。
2. 运行 `git status` 与 `git log -5 --oneline` 确认当前分支与未提交修改。
3. 不得重新初始化仓库或重复已完成且通过验证的任务，直接从 `PROJECT_STATUS.md` 标记的下一步恢复执行。
4. 若本地有已缓存的模型文件，位于 `models/`（已被 `.gitignore` 忽略），不要删除以免重复下载。
