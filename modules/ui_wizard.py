# -*- coding: utf-8 -*-
"""「AI直播」(AIzb) 首次启动环境检测与故障引导向导。"""
from __future__ import annotations

import platform
from typing import Callable, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from modules.hardware import detect_hardware
from modules.model_downloader import are_core_models_ready
from modules.paths import get_icon_path, resolve_binary
from modules.settings import get_pref, save_settings, set_pref


class StartupWizardDialog(QDialog):
    """检查系统兼容性、FFmpeg、GPU 加速、模型完整性与摄像头可用性。"""

    def __init__(
        self,
        parent=None,
        open_models_cb: Optional[Callable[[], None]] = None,
        get_cameras_cb: Optional[Callable[[], tuple]] = None,
    ) -> None:
        super().__init__(parent)
        self._open_models_cb = open_models_cb
        self._get_cameras_cb = get_cameras_cb

        self.setWindowTitle("AI直播 — 运行环境智能检测")
        icon_path = get_icon_path()
        if icon_path:
            self.setWindowIcon(QIcon(icon_path))
        self.resize(620, 560)

        root = QVBoxLayout(self)
        root.setSpacing(10)

        title = QLabel("<h3>欢迎使用「AI直播」— 首次启动环境自检</h3>")
        root.addWidget(title)
        desc = QLabel(
            "软件已自动检测您的电脑硬件、视频处理组件、模型完整性与摄像头状态。"
            "若某项显示提示，请按下方中文指引操作后点击「重新检测」。"
        )
        desc.setWordWrap(True)
        root.addWidget(desc)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        root.addWidget(self._scroll, 1)

        self._chk_skip = QCheckBox("环境已就绪，下次启动不再自动弹出此向导")
        self._chk_skip.setChecked(bool(get_pref("first_run_completed", False)))
        root.addWidget(self._chk_skip)

        btn_row = QHBoxLayout()
        btn_recheck = QPushButton("重新检测")
        btn_recheck.clicked.connect(self.run_checks)
        btn_models = QPushButton("打开模型管理")
        btn_models.clicked.connect(self._on_open_models)
        btn_done = QPushButton("进入 AI直播")
        btn_done.setObjectName("primary")
        btn_done.clicked.connect(self._on_done)

        btn_row.addWidget(btn_recheck)
        btn_row.addWidget(btn_models)
        btn_row.addStretch(1)
        btn_row.addWidget(btn_done)
        root.addLayout(btn_row)

        self.run_checks()

    def _on_open_models(self) -> None:
        if self._open_models_cb is not None:
            self._open_models_cb()
            self.run_checks()

    def _on_done(self) -> None:
        set_pref("first_run_completed", self._chk_skip.isChecked())
        save_settings()
        self.accept()

    def _add_item(self, layout: QVBoxLayout, name: str, status: str, ok: bool, detail: str) -> None:
        card = QFrame()
        card.setStyleSheet(
            "QFrame { background-color: #242438; border: 1px solid #3a3a52; border-radius: 6px; padding: 6px; }"
        )
        v = QVBoxLayout(card)
        v.setSpacing(4)
        top = QHBoxLayout()
        lbl_name = QLabel(f"<b>{name}</b>")
        color = "#52d681" if ok else "#ffb74d"
        lbl_stat = QLabel(f"<span style='color:{color}; font-weight:bold;'>{status}</span>")
        lbl_stat.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        top.addWidget(lbl_name)
        top.addWidget(lbl_stat)
        v.addLayout(top)
        lbl_detail = QLabel(detail)
        lbl_detail.setWordWrap(True)
        lbl_detail.setStyleSheet("color: #c5cbe3; border: none;")
        v.addWidget(lbl_detail)
        layout.addWidget(card)

    def run_checks(self) -> None:
        container = QWidget()
        v = QVBoxLayout(container)
        v.setSpacing(8)

        # 1. 系统与架构
        sys_name = platform.system()
        arch = platform.machine()
        os_ok = (sys_name == "Windows" and "64" in platform.architecture()[0]) or (
            sys_name == "Darwin" and arch.lower() in ("arm64", "aarch64")
        )
        self._add_item(
            v,
            "1. 操作系统与处理器架构",
            "通过" if os_ok else "提示",
            os_ok,
            f"当前系统：{sys_name} {platform.release()} ({arch})。"
            + ("" if os_ok else "建议使用 Windows 10/11 64位 或 macOS Apple Silicon (M系列) 设备。"),
        )

        # 2. FFmpeg 组件
        ff = resolve_binary("ffmpeg")
        fp = resolve_binary("ffprobe")
        ff_ok = bool(ff and fp)
        self._add_item(
            v,
            "2. 视频编解码引擎 (FFmpeg)",
            "已就绪" if ff_ok else "未检测到",
            ff_ok,
            f"已定位视频处理组件：{ff}" if ff_ok else "未找到 FFmpeg，实时摄像头仍可使用，但视频文件导出将受限。请安装完整发行包或确保 ffmpeg 在系统 PATH 中。",
        )

        # 3. GPU 与推理加速探测
        hw = detect_hardware(force_refresh=True)
        gpu_names = "、".join(hw.gpus) if hw.gpus else "未识别到独立显卡"
        accel_ok = hw.active_key != "cpu"
        detail = f"识别显卡：{gpu_names} | 当前实际生效后端：{hw.active_label}。"
        if hw.nvidia_driver:
            detail += f"（NVIDIA 驱动版本：{hw.nvidia_driver}）"
        if hw.recommendation:
            detail += f"\n建议：{hw.recommendation}"
        self._add_item(
            v,
            "3. 硬件加速推理后端（实测探针）",
            "GPU 加速已激活" if accel_ok else "CPU 兼容模式",
            accel_ok,
            detail,
        )

        # 4. 模型完整性
        models_ok = are_core_models_ready()
        self._add_item(
            v,
            "4. 核心 AI 模型完整性",
            "已就绪" if models_ok else "缺少必需模型",
            models_ok,
            "换脸与人脸检测模型已完整就绪，可离线运行。"
            if models_ok
            else "首次使用需要下载核心换脸与检测模型（约 600 MB），或导入离线模型包。请点击下方「打开模型管理」一键下载或导入。",
        )

        # 5. 摄像头检测
        cam_ok = False
        cam_detail = "未能检测摄像头。"
        if self._get_cameras_cb is not None:
            indices, names = self._get_cameras_cb()
            cam_ok = bool(indices)
            if cam_ok:
                cam_detail = f"已检测到 {len(indices)} 个摄像头：{', '.join(names)}。"
            else:
                cam_detail = (
                    "未检测到可用摄像头。请检查 USB 摄像头连接、系统「隐私与安全性 → 摄像头」权限，"
                    "并关闭可能占用摄像头的其他视频软件后重试（仅做图片/视频替换可忽略此项）。"
                )
        self._add_item(
            v,
            "5. 摄像头设备与访问权限",
            "可用" if cam_ok else "未检测到",
            cam_ok,
            cam_detail,
        )

        v.addStretch(1)
        self._scroll.setWidget(container)
