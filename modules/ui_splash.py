# -*- coding: utf-8 -*-
"""「AI直播」(AIzb) 启动画面组件。"""
from __future__ import annotations

import os
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
from PySide6.QtWidgets import QSplashScreen

import modules.metadata as metadata
from modules.paths import get_asset_path


class BrandSplashScreen(QSplashScreen):
    """显示「AI直播」Logo、版本号与初始化阶段提示的启动画面。"""

    def __init__(self) -> None:
        splash_file = get_asset_path("splash.png")
        if os.path.isfile(splash_file):
            pixmap = QPixmap(splash_file)
        else:
            pixmap = QPixmap(640, 340)
            pixmap.fill(QColor("#141828"))
        super().__init__(pixmap, Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint)
        self._message = f"正在启动 {metadata.name} v{metadata.version}..."
        self._font = QFont("Microsoft YaHei UI", 10)

    def set_stage(self, text: str) -> None:
        self._message = text
        self.showMessage(
            f"  {text}    (v{metadata.version})",
            Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignLeft,
            QColor("#dbe7ff"),
        )
        self.repaint()

    def drawContents(self, painter: QPainter) -> None:
        painter.setFont(self._font)
        super().drawContents(painter)
