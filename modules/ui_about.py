# -*- coding: utf-8 -*-
"""「AI直播」(AIzb) 关于软件与合规声明弹窗。"""
from __future__ import annotations

import os
import platform
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

import modules.metadata as metadata
from modules.hardware import detect_hardware
from modules.paths import get_icon_path, get_logs_dir, get_models_dir, get_user_data_dir


def _open_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)
    QDesktopServices.openUrl(QUrl.fromLocalFile(path))


class AboutDialog(QDialog):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"关于 {metadata.name}")
        icon_path = get_icon_path()
        if icon_path:
            self.setWindowIcon(QIcon(icon_path))
        self.resize(560, 500)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        header = QLabel(f"<h2>{metadata.name} ({metadata.app_id}) v{metadata.version}</h2>")
        header.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(header)

        hw = detect_hardware()
        gpu_text = "、".join(hw.gpus) if hw.gpus else "未检测到独立显卡"
        info_text = (
            f"<p><b>版本类型：</b>{metadata.edition} &nbsp;|&nbsp; "
            f"<b>系统：</b>{platform.system()} {platform.release()} ({platform.machine()})</p>"
            f"<p><b>显卡设备：</b>{gpu_text}</p>"
            f"<p><b>当前加速后端：</b>{hw.active_label} (<code>{hw.active_provider}</code>)</p>"
        )
        info_lbl = QLabel(info_text)
        info_lbl.setWordWrap(True)
        layout.addWidget(info_lbl)

        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setHtml(
            f"""
            <h4>隐私保护与本地运行声明</h4>
            <ul>
              <li><b>100% 本地 AI 推理：</b>本软件所有人脸检测、特征提取、换脸与高清修复均在您的本地电脑完成，绝不向任何云端服务器上传摄像头画面或人脸照片。</li>
              <li><b>合法授权使用规范：</b>请仅使用您本人或已获得明确书面授权的人脸素材；对外发布合成视频或直播画面时，请保留明显的 AI 合成内容标识并遵守所在平台规则与法律法规。</li>
            </ul>
            <h4>技术基线与开源致谢</h4>
            <p>
              本软件基于开源项目 <a href="{metadata.upstream_repo}">{metadata.upstream_name}</a>
              （基线 Commit: <code>{metadata.upstream_commit[:10]}</code>）进行商业级本地化与跨平台深度优化，
              遵循 <b>{metadata.license_name}</b> 开源许可协议。感谢 InsightFace、ONNX Runtime、FFmpeg 与 PySide6 开源社区。
            </p>
            <p><b>数据与配置目录：</b><code>{get_user_data_dir()}</code></p>
            <p><b>模型存储目录：</b><code>{get_models_dir()}</code></p>
            <p><b>诊断日志目录：</b><code>{get_logs_dir()}</code></p>
            """
        )
        layout.addWidget(browser, 1)

        btn_row = QHBoxLayout()
        btn_logs = QPushButton("打开日志目录")
        btn_logs.clicked.connect(lambda: _open_dir(get_logs_dir()))
        btn_models = QPushButton("打开模型目录")
        btn_models.clicked.connect(lambda: _open_dir(get_models_dir()))
        btn_close = QPushButton("关闭")
        btn_close.setObjectName("primary")
        btn_close.clicked.connect(self.accept)
        btn_row.addWidget(btn_logs)
        btn_row.addWidget(btn_models)
        btn_row.addStretch(1)
        btn_row.addWidget(btn_close)
        layout.addLayout(btn_row)
