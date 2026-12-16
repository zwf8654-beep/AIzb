# AGENTS.md — 「AI直播」(AIzb) AI 工程开发规范

所有接手或协同开发本项目的 AI 工程师必须严格遵守以下规范：

1. **真实性第一**：绝不编造测试结果、性能数据、文件路径、构建产物或下载链接；所有完成声明必须对应真实可执行命令输出或文件校验值。
2. **保护核心功能**：品牌重塑（「AI直播」）、简体中文化与 UI 升级不得删除或降级原项目任何核心换脸/增强/遮罩/映射/导出能力。
3. **路径与编码规范**：
   - 严禁硬编码个人本地路径（如用户名目录或个人代理地址）。
   - 所有文件读写显式指定 `encoding="utf-8"`。
   - 所有运行期可写路径必须经由 `modules/paths.py` 解析，保证无管理员权限安装至 `Program Files` 或 `.app` 后仍可正常工作。
   - Windows 图片/路径读写须兼容中文与空格路径（使用 `imread_unicode` / `imwrite_unicode`）。
4. **Windows 子进程与黑框**：任何由 GUI 触发的 `subprocess`（如 `ffmpeg`、`ffprobe`、`nvidia-smi`）在 Windows 上必须传入 `creationflags=subprocess.CREATE_NO_WINDOW`。
5. **进度同步**：每完成一个阶段或重要任务，立即同步更新 `PROJECT_STATUS.md`、`CHANGELOG.md`、`TEST_REPORT.md` / `BUILD_REPORT.md` 并执行 Git 提交。
6. **Shell 环境注意**：本开发机为 Windows PowerShell 5.1，执行多条命令请使用 `;` 并检查 `$LASTEXITCODE`，禁止使用 `&&` 或 `||`。
