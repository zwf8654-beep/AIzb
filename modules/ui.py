"""PySide6 UI for AI直播 (AIzb).

Public API kept stable for the rest of the codebase:
    init(start, destroy, lang) -> _Window
        Returned object has .mainloop() that core.py calls.
    update_status(text)
        Thread-safe; routed through Qt signal when called off-UI.
    check_and_ignore_nsfw(target, destroy=None) -> bool
"""

from __future__ import annotations

import os
import platform
import queue
import sys
import tempfile
import threading
import time
from typing import Callable, List, Optional, Tuple

import cv2
import numpy as np
import requests
from PIL import Image, ImageOps
from PySide6.QtCore import (
    QObject,
    QThread,
    QTimer,
    Qt,
    QUrl,
    Signal,
)
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

import modules.globals
import modules.metadata
import modules.hardware as hardware
import modules.logging_setup as log_setup
import modules.model_downloader as model_dl
import modules.paths as paths
import modules.presets as presets
import modules.settings as app_settings
import modules.watermark as watermark
from modules import imread_unicode
from modules.capturer import get_video_frame, get_video_frame_total
from modules.face_analyser import (
    add_blank_map,
    detect_many_faces_fast,
    detect_one_face_fast,
    ensure_landmarks,
    get_one_face,
    get_unique_faces_from_target_image,
    get_unique_faces_from_target_video,
    has_valid_map,
    masking_needs_landmarks,
    reset_face_analyser,
    simplify_maps,
)
from modules.gettext import SUPPORTED_LANGUAGES, LanguageManager
from modules.gpu_processing import gpu_cvt_color, gpu_flip, gpu_resize
from modules.processors.frame.core import get_frame_processors_modules
from modules.utilities import (
    has_image_extension,
    is_image,
    is_video,
)
from modules.video_capture import VideoCapturer

if platform.system() == "Windows":
    from pygrabber.dshow_graph import FilterGraph


# ─── constants ────────────────────────────────────────────────────────────

ROOT_HEIGHT = 820
ROOT_WIDTH = 620

PREVIEW_MAX_HEIGHT = 700
PREVIEW_MAX_WIDTH = 1200
PREVIEW_DEFAULT_WIDTH = 640
PREVIEW_DEFAULT_HEIGHT = 360

POPUP_WIDTH = 750
POPUP_HEIGHT = 810
POPUP_SCROLL_WIDTH = 720
POPUP_SCROLL_HEIGHT = 700

POPUP_LIVE_WIDTH = 900
POPUP_LIVE_HEIGHT = 820
POPUP_LIVE_SCROLL_WIDTH = 870
POPUP_LIVE_SCROLL_HEIGHT = 700

MAPPER_PREVIEW_SIZE = 100
THUMBNAIL_SIZE = (640, 640)


# ─── Commercial Dark Slate QSS ────────────────────────────────────────────

QSS = """
QWidget {
    color: #e6e9f4;
    font-family: "Microsoft YaHei UI", "PingFang SC", "Hiragino Sans GB", "Segoe UI", "Noto Sans CJK SC", sans-serif;
    font-size: 13px;
}
QMainWindow, QDialog, QWidget#simple, QWidget#mapper, QScrollArea, QStatusBar, QWidget#preview {
    background-color: #181a26;
}
QGroupBox {
    border: 1px solid #31364d;
    border-radius: 8px;
    margin-top: 10px;
    padding: 8px 8px 6px 8px;
    color: #88aaff;
    font-weight: 600;
    background-color: #1e2130;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 6px;
    color: #9bb8ff;
}
QPushButton, QComboBox, QComboBox QAbstractItemView, QToolTip {
    background-color: #25293d;
    selection-background-color: #365094;
    border: 1px solid #3b425e;
    border-radius: 6px;
    padding: 5px 10px;
}
QPushButton, QComboBox { min-height: 24px; }
QPushButton:hover, QComboBox:hover { border-color: #6384d6; background-color: #2f354e; }
QPushButton:focus, QComboBox:focus, QSlider:focus { border: 1px solid #7aa2ff; }
QPushButton:pressed { background-color: #364a82; }
QPushButton#primary { background-color: #38b86c; color: #0c1b12; font-weight: bold; border-color: #46cb7b; }
QPushButton#primary:hover { background-color: #4bd080; }
QPushButton#primary:pressed { background-color: #2ea25d; }
QPushButton#modeActive { background-color: #3a63c8; color: #ffffff; font-weight: bold; border-color: #6891f5; }
QPushButton#exit { background: transparent; border: none; color: #b7bdd6; padding: 0 8px; }
QPushButton#exit:hover { color: #ffaaa5; background: #392735; }
QPushButton#icon { font-size: 16px; padding: 0; }
QPushButton:disabled, QPushButton#primary:disabled, QComboBox:disabled {
    color: #888ea6;
    background: #232636;
}
QCheckBox { spacing: 7px; color: #eef2ff; }
QCheckBox::indicator { width: 16px; height: 16px; }
QCheckBox::indicator:unchecked {
    width: 14px; height: 14px;
    background: #1b2030;
    border: 1px solid #8ea8e6;
    border-radius: 3px;
}
QCheckBox::indicator:unchecked:hover { background: #364a82; }
QSlider:horizontal { min-height: 20px; border: 1px solid transparent; }
QSlider::groove:horizontal { height: 5px; background: #333952; border-radius: 2px; }
QSlider::handle:horizontal {
    background: #7aa2ff;
    width: 14px;
    margin: -5px 0;
    border-radius: 7px;
}
QSlider::sub-page:horizontal { background: #7aa2ff; border-radius: 2px; }
QLabel#imageDrop, QLabel#mappedFace {
    background: #23273a;
    border: 1px dashed #424a6b;
    border-radius: 8px;
    color: #b7bdd6;
    padding: 0;
}
QLabel#value { color: #acc2ff; font-weight: 600; }
QLabel#badge {
    background-color: #232942;
    border: 1px solid #3c4b75;
    border-radius: 4px;
    padding: 2px 8px;
    color: #9ec0ff;
    font-size: 12px;
}
QLabel#notice {
    color: #9fa9c7;
    font-size: 12px;
    padding: 2px 4px;
}
QStatusBar { border-top: 1px solid #31364d; padding: 2px; }
QStatusBar::item, QScrollArea { border: none; }
QScrollBar:vertical { background: #181a26; width: 8px; }
QScrollBar::handle:vertical { background: #484f6e; border-radius: 4px; min-height: 20px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


# ─── module-level state ───────────────────────────────────────────────────

_APP: Optional[QApplication] = None
_MAIN: Optional["MainWindow"] = None
_PREVIEW: Optional["PreviewWindow"] = None
_WEBCAM_PREVIEW: Optional["WebcamPreviewWindow"] = None
WORKER_SHUTDOWN_GRACE_MS = 30000
ASYNC_SWAP_FACE_LOSS_GRACE_S = 0.5
_MAPPER: Optional["MapperDialog"] = None
_LIVE_MAPPER: Optional["LiveMapperDialog"] = None
_LANG: Optional[LanguageManager] = None
_BRIDGE: Optional["_UIBridge"] = None


def _(text: str) -> str:
    """Translate via LanguageManager; falls back to identity."""
    if _LANG is None:
        return text
    return _LANG._(text)


_RECENT_SOURCE_DIR: Optional[str] = None
_RECENT_TARGET_DIR: Optional[str] = None
_RECENT_OUTPUT_DIR: Optional[str] = None

_IMAGE_FILE_FILTER = "图片文件 (" + " ".join(
    f"*{ext}" for ext in modules.globals.IMAGE_EXTENSIONS
) + ")"
_MEDIA_FILE_FILTER = "图片与视频 (" + " ".join(
    f"*{ext}" for ext in (*modules.globals.IMAGE_EXTENSIONS, *modules.globals.VIDEO_EXTENSIONS)
) + ")"
_VIDEO_FILE_FILTER = "视频文件 (" + " ".join(
    f"*{ext}" for ext in modules.globals.VIDEO_EXTENSIONS
) + ")"


# ─── image utilities ─────────────────────────────────────────────────────


def fit_image_to_size(image, width: int, height: int):
    """BGR ndarray → BGR ndarray scaled to fit within (width, height)."""
    if width is None and height is None or width <= 0 or height <= 0:
        return image
    h, w = image.shape[:2]
    ratio_w = width / w
    ratio_h = height / h
    ratio = min(ratio_w, ratio_h)
    new_size = (max(1, int(w * ratio)), max(1, int(h * ratio)))
    return gpu_resize(image, dsize=new_size)


def _bgr_to_qpixmap(bgr: np.ndarray) -> QPixmap:
    """Zero-copy BGR ndarray → QPixmap."""
    h, w = bgr.shape[:2]
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    qimg = QImage(rgb.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
    return QPixmap.fromImage(qimg)


def _pil_to_qpixmap(image: Image.Image) -> QPixmap:
    """PIL.Image → QPixmap."""
    image = image.convert("RGBA")
    data = image.tobytes("raw", "RGBA")
    qimg = QImage(data, image.width, image.height, QImage.Format.Format_RGBA8888)
    return QPixmap.fromImage(qimg.copy())


def render_image_preview(image_path: str, size: Tuple[int, int]) -> QPixmap:
    image = Image.open(image_path)
    if size:
        image = ImageOps.contain(ImageOps.exif_transpose(image), size, Image.LANCZOS)
    return _pil_to_qpixmap(image)


def render_video_preview(
    video_path: str, size: Tuple[int, int], frame_number: int = 0
) -> Optional[QPixmap]:
    capture = cv2.VideoCapture(video_path)
    try:
        if frame_number:
            capture.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
        has_frame, frame = capture.read()
        if not has_frame:
            return None
        image = Image.fromarray(gpu_cvt_color(frame, cv2.COLOR_BGR2RGB))
        if size:
            image = ImageOps.contain(image, size, Image.LANCZOS)
        return _pil_to_qpixmap(image)
    finally:
        capture.release()


# ─── persistence ─────────────────────────────────────────────────────────


def save_switch_states():
    app_settings.save_settings()


def load_switch_states():
    app_settings.load_settings()


# ─── thread-safe status bridge ───────────────────────────────────────────


class _UIBridge(QObject):
    """Single QObject that owns cross-thread signals."""

    statusChanged = Signal(str)
    errorRaised = Signal(str, str)


def _emit_status(text: str) -> None:
    if _BRIDGE is None:
        print(text)
        return
    _BRIDGE.statusChanged.emit(text)


# ─── public API ──────────────────────────────────────────────────────────


def update_status(text: str) -> None:
    """Thread-safe status update — uses signal if called off-UI thread."""
    _emit_status(_(text))
    if _APP is not None and QThread.currentThread() is _APP.thread():
        # On UI thread — flush events so the user sees the update during
        # long synchronous start() runs.
        _APP.processEvents()


def check_and_ignore_nsfw(target, destroy: Optional[Callable] = None) -> bool:
    from numpy import ndarray
    from modules.predicter import predict_frame, predict_image, predict_video

    check_nsfw = None
    if isinstance(target, str):
        check_nsfw = predict_image if has_image_extension(target) else predict_video
    elif isinstance(target, ndarray):
        check_nsfw = predict_frame

    if check_nsfw and check_nsfw(target):
        if destroy:
            destroy(to_quit=False)
        update_status("Processing ignored!")
        return True
    return False


# ─── camera enumeration (unchanged from tk version) ──────────────────────


def get_available_cameras() -> Tuple[List[int], List[str]]:
    if platform.system() == "Windows":
        try:
            graph = FilterGraph()
            devices = graph.get_input_devices()
            if devices:
                return list(range(len(devices))), devices
            return [], ["No cameras found"]
        except Exception as exc:
            print(f"Error detecting cameras: {exc}")
            return [], ["No cameras found"]

    if platform.system() == "Darwin":
        return [0, 1], ["Camera 0", "Camera 1"]

    # Linux probe
    indices: List[int] = []
    names: List[str] = []
    for i in range(10):
        cap = cv2.VideoCapture(f"/dev/video{i}")
        if cap.isOpened():
            indices.append(i)
            names.append(f"Camera {i}")
            cap.release()
    return (indices, names) if names else ([], ["No cameras found"])


# ─── main window ─────────────────────────────────────────────────────────


class _MediaGroup(QGroupBox):
    """Accept one local file anywhere in the source or target panel."""

    dropped = Signal(str)

    def __init__(self, title: str, allow_video: bool = False):
        super().__init__(title)
        self.setAcceptDrops(True)
        self.allow_video = allow_video

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if len(urls) == 1 and urls[0].isLocalFile():
            path = urls[0].toLocalFile()
            if is_image(path) or (self.allow_video and is_video(path)):
                event.acceptProposedAction()

    def dropEvent(self, event):
        self.dropped.emit(event.mimeData().urls()[0].toLocalFile())
        event.acceptProposedAction()


class _MediaLabel(QLabel):
    """Fit the thumbnail to its panel without cropping or distorting the selection."""

    def __init__(self, placeholder: str, video: bool):
        super().__init__()
        self.setObjectName("imageDrop")
        self.setAccessibleName(placeholder)
        self.setMinimumSize(140, 120)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self._placeholder = placeholder
        self._allow_video = video
        self._pixmap = QPixmap()

    def setPixmap(self, pixmap: QPixmap) -> None:
        self._pixmap = pixmap
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        bounds = self.rect().adjusted(5, 5, -5, -5)
        if not self._pixmap.isNull():
            size = self._pixmap.size().scaled(bounds.size(), Qt.AspectRatioMode.KeepAspectRatio)
            bounds.setSize(size)
            bounds.moveCenter(self.rect().center())
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            painter.drawPixmap(bounds, self._pixmap)
            return

        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#91afff"), 2))
        painter.translate(bounds.center())
        if self._allow_video:
            painter.drawRoundedRect(-17, -27, 34, 26, 4, 4)
            painter.drawEllipse(-11, -22, 4, 4)
            painter.drawLine(-16, -6, -6, -13)
            painter.drawLine(-6, -13, -2, -10)
            painter.drawLine(-2, -10, 7, -19)
            painter.drawLine(7, -19, 16, -10)
        else:
            painter.drawEllipse(-7, -29, 14, 14)
            painter.drawArc(-14, -11, 28, 22, 0, 180 * 16)
        painter.resetTransform()
        painter.setPen(QColor("#c0c7dd"))
        bounds.setTop(bounds.center().y() + 10)
        painter.drawText(bounds, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop |
                         Qt.TextFlag.TextWordWrap, self._placeholder)


class _ComboBox(QComboBox):
    def wheelEvent(self, event):
        # Let scrolling reach the surrounding settings panel.
        event.ignore()


class _Slider(QSlider):
    def wheelEvent(self, event):
        event.ignore()


class _Switch(QCheckBox):
    def __init__(self, text: str, initial: bool, tooltip: str = ""):
        super().__init__(text)
        self.setChecked(initial)
        self.setToolTip(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)


class MainWindow(QMainWindow):
    def __init__(self, start_cb: Callable, destroy_cb: Callable):
        super().__init__()
        load_switch_states()
        self._start_cb = start_cb
        self._destroy_cb = destroy_cb
        self._syncing_controls = False

        self.setWindowTitle(
            f"{modules.metadata.name} v{modules.metadata.version} — {modules.metadata.edition}"
        )
        icon_path = paths.get_icon_path()
        if icon_path:
            self.setWindowIcon(QIcon(icon_path))
        self.setMinimumSize(460, 480)
        saved_size = app_settings.get_pref("window_size", None)
        if isinstance(saved_size, (list, tuple)) and len(saved_size) == 2:
            self.resize(max(460, int(saved_size[0])), max(480, int(saved_size[1])))
        else:
            self.resize(ROOT_WIDTH, min(ROOT_HEIGHT, self.screen().availableGeometry().height() - 64))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.setCentralWidget(scroll)
        root = QWidget()
        root.setObjectName("simple")
        scroll.setWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        layout.addLayout(self._build_toolbar())
        self.lbl_privacy_notice = QLabel(
            "隐私提示：纯本地 AI 推理，不上传照片或摄像头画面 · 请仅使用本人或已获授权的人脸素材"
        )
        self.lbl_privacy_notice.setObjectName("notice")
        self.lbl_privacy_notice.setWordWrap(True)
        layout.addWidget(self.lbl_privacy_notice)

        layout.addLayout(self._build_image_row(), 1)
        self.card_preset = self._build_preset_card()
        layout.addWidget(self.card_preset)
        self.card_swapper = self._build_swapper_card()
        layout.addWidget(self.card_swapper)
        self.card_enhancer = self._build_enhancer_card()
        layout.addWidget(self.card_enhancer)
        self.card_masking = self._build_masking_card()
        layout.addWidget(self.card_masking)
        self.card_action = self._build_action_card()
        layout.addWidget(self.card_action)
        self.card_camera = self._build_camera_card()
        layout.addWidget(self.card_camera)
        self.card_system = self._build_system_card()
        layout.addWidget(self.card_system)

        self.statusBar().showMessage(_("Ready"))
        self.lbl_backend_badge = QLabel("")
        self.lbl_backend_badge.setObjectName("badge")
        self._refresh_backend_badge()
        self.statusBar().addPermanentWidget(self.lbl_backend_badge)

        self.btn_destroy = QPushButton(_("Exit"))
        self.btn_destroy.setObjectName("exit")
        self.btn_destroy.setToolTip(_("Stop processing and close the application"))
        self.btn_destroy.clicked.connect(self.close)
        self.statusBar().addPermanentWidget(self.btn_destroy)

        self._apply_ui_mode(getattr(modules.globals, "ui_mode", "simple"))

    def _build_toolbar(self) -> QHBoxLayout:
        bar = QHBoxLayout()
        bar.setSpacing(6)

        self.btn_mode_simple = QPushButton(_("Simple Mode"))
        self.btn_mode_advanced = QPushButton(_("Advanced Mode"))
        self.btn_mode_simple.clicked.connect(lambda: self._switch_ui_mode("simple"))
        self.btn_mode_advanced.clicked.connect(lambda: self._switch_ui_mode("advanced"))
        bar.addWidget(self.btn_mode_simple)
        bar.addWidget(self.btn_mode_advanced)

        bar.addStretch(1)

        self.btn_models = QPushButton(_("Model Manager"))
        self.btn_models.clicked.connect(self._open_model_manager)
        self.btn_wizard = QPushButton(_("System Check"))
        self.btn_wizard.clicked.connect(self._open_wizard)
        self.btn_about = QPushButton(_("About"))
        self.btn_about.clicked.connect(self._open_about)

        self.cb_lang = _ComboBox()
        self.cb_lang.setToolTip(_("Language"))
        self._lang_codes = list(SUPPORTED_LANGUAGES.keys())
        for code in self._lang_codes:
            self.cb_lang.addItem(SUPPORTED_LANGUAGES[code])
        cur_lang = getattr(modules.globals, "lang", "zh")
        if cur_lang in self._lang_codes:
            self.cb_lang.setCurrentIndex(self._lang_codes.index(cur_lang))
        self.cb_lang.currentIndexChanged.connect(self._on_language_change)

        bar.addWidget(self.btn_models)
        bar.addWidget(self.btn_wizard)
        bar.addWidget(self.cb_lang)
        bar.addWidget(self.btn_about)
        return bar

    def _build_preset_card(self) -> QGroupBox:
        card = QGroupBox(_("Performance Preset"))
        row = QHBoxLayout(card)
        self.cb_preset = _ComboBox()
        self._preset_keys = ["fast", "balanced", "quality", "custom"]
        self._preset_labels = [
            _("Preset Fast"),
            _("Preset Balanced"),
            _("Preset Quality"),
            _("Preset Custom"),
        ]
        for lbl in self._preset_labels:
            self.cb_preset.addItem(lbl)
        cur_preset = getattr(modules.globals, "performance_preset", "balanced")
        idx = self._preset_keys.index(cur_preset) if cur_preset in self._preset_keys else 1
        self.cb_preset.setCurrentIndex(idx)
        self.cb_preset.currentIndexChanged.connect(self._on_preset_change)

        self.sw_watermark_simple = _Switch(
            _("AI Watermark"),
            getattr(modules.globals, "watermark_enabled", True),
            _("Show AI synthetic watermark on preview and exports"),
        )
        self.sw_watermark_simple.toggled.connect(self._on_watermark_toggled)

        row.addWidget(self.cb_preset, 2)
        row.addWidget(self.sw_watermark_simple, 1)
        return card

    def _build_system_card(self) -> QGroupBox:
        card = QGroupBox("硬件加速与系统维护")
        layout = QVBoxLayout(card)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel(_("Backend") + ":"))
        self.cb_backend = _ComboBox()
        self._backend_keys = ["auto", "cuda", "dml", "openvino", "coreml", "cpu"]
        backend_labels = [
            _("Backend Auto"),
            "NVIDIA CUDA (独立显卡)",
            "DirectML (AMD/Intel/通用 GPU)",
            "Intel OpenVINO (核显/酷睿)",
            "Apple CoreML (M系列芯片)",
            "纯 CPU 兼容模式",
        ]
        for lbl in backend_labels:
            self.cb_backend.addItem(lbl)
        cur_be = getattr(modules.globals, "preferred_backend", "auto")
        if cur_be in self._backend_keys:
            self.cb_backend.setCurrentIndex(self._backend_keys.index(cur_be))
        self.cb_backend.currentIndexChanged.connect(self._on_backend_change)
        row1.addWidget(self.cb_backend, 1)
        layout.addLayout(row1)

        row2 = QHBoxLayout()
        self.sw_live_mirror = self._switch("live_mirror", "画面水平镜像", "开启后实时摄像头预览呈自拍镜像显示")
        self.sw_live_resizable = self._switch("live_resizable", "预览窗口可自由缩放", "允许自由拖拽调整实时直播窗口大小")
        self.sw_nsfw = self._switch("nsfw_filter", "安全内容过滤", "开启内置不当画面拦截校验")
        row2.addWidget(self.sw_live_mirror, 1)
        row2.addWidget(self.sw_live_resizable, 1)
        row2.addWidget(self.sw_nsfw, 1)
        layout.addLayout(row2)

        row3 = QHBoxLayout()
        btn_logs = QPushButton("打开日志目录")
        btn_logs.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(paths.get_logs_dir()))
        )
        btn_reset = QPushButton(_("Reset Defaults"))
        btn_reset.clicked.connect(self._on_reset_defaults)
        row3.addWidget(btn_logs)
        row3.addStretch(1)
        row3.addWidget(btn_reset)
        layout.addLayout(row3)
        return card

    def _switch_ui_mode(self, mode: str) -> None:
        modules.globals.ui_mode = mode
        app_settings.set_pref("ui_mode", mode)
        self._apply_ui_mode(mode)
        save_switch_states()

    def _apply_ui_mode(self, mode: str) -> None:
        is_adv = mode == "advanced"
        self.btn_mode_simple.setObjectName("" if is_adv else "modeActive")
        self.btn_mode_advanced.setObjectName("modeActive" if is_adv else "")
        for b in (self.btn_mode_simple, self.btn_mode_advanced):
            b.style().unpolish(b)
            b.style().polish(b)

        # 高级专属控件显隐
        self.target_group.setVisible(is_adv)
        self.btn_swap.setVisible(is_adv)
        self.btn_random_face.setVisible(is_adv)
        self.card_enhancer.setVisible(is_adv)
        self.card_masking.setVisible(is_adv)
        self.card_action.setVisible(is_adv)
        self.card_system.setVisible(is_adv)

        # 简洁模式保留主清晰度/融合强度与核心实时控制，隐藏高级微调开关
        self.swapper_flags_widget.setVisible(is_adv)
        self.sharpness_row_widget.setVisible(is_adv)
        self.live_adv_widget.setVisible(is_adv)

    def _refresh_backend_badge(self) -> None:
        report = hardware.detect_hardware(preferred_backend=getattr(modules.globals, "preferred_backend", "auto"))
        self.lbl_backend_badge.setText(f"后端: {report.active_label}")

    def _on_preset_change(self, idx: int) -> None:
        if self._syncing_controls or not (0 <= idx < len(self._preset_keys)):
            return
        key = self._preset_keys[idx]
        presets.apply_preset(key)
        self._sync_controls_from_globals()
        save_switch_states()
        self.set_status(f"已切换性能模式：{self._preset_labels[idx]}")

    def _sync_controls_from_globals(self) -> None:
        self._syncing_controls = True
        try:
            cur_res = tuple(modules.globals.capture_resolution)
            res_idx = next((i for i, (_, wh) in enumerate(self._resolution_options) if wh == cur_res), 0)
            self.cb_resolution.setCurrentIndex(res_idx)
            cur_det = int(modules.globals.det_size)
            if cur_det in self._det_size_options:
                self.cb_det_size.setCurrentIndex(self._det_size_options.index(cur_det))
            self.sw_poisson.setChecked(bool(modules.globals.poisson_blend))
            self.sw_async_swap.setChecked(bool(modules.globals.live_async_swap))
            self.sw_color_fix.setChecked(bool(modules.globals.color_correction))
            self.sw_many_faces.setChecked(bool(modules.globals.many_faces))
            self.sw_map_faces.setChecked(bool(modules.globals.map_faces))
            self.sw_show_fps.setChecked(bool(modules.globals.show_fps))
            self.sw_watermark_simple.setChecked(bool(getattr(modules.globals, "watermark_enabled", True)))
            self.s_transparency.setValue(round(modules.globals.opacity * 100))
            self.s_sharpness.setValue(round(modules.globals.sharpness * 10))
            self.s_forehead.setValue(round(100 * (1 - modules.globals.forehead_height)))
            enh = "None"
            if modules.globals.fp_ui.get("face_enhancer"):
                enh = "GFPGAN"
            elif modules.globals.fp_ui.get("face_enhancer_gpen512"):
                enh = "GPEN-512"
            elif modules.globals.fp_ui.get("face_enhancer_gpen256"):
                enh = "GPEN-256"
            enh_idx = self._enhancer_keys.index(enh) if enh in self._enhancer_keys else 0
            self.cb_enhancer.setCurrentIndex(enh_idx)
        finally:
            self._syncing_controls = False

    def _on_watermark_toggled(self, checked: bool) -> None:
        modules.globals.watermark_enabled = checked
        app_settings.set_pref("watermark_enabled", checked)
        save_switch_states()
        self._schedule_preview()

    def _on_backend_change(self, idx: int) -> None:
        if self._syncing_controls or not (0 <= idx < len(self._backend_keys)):
            return
        key = self._backend_keys[idx]
        modules.globals.preferred_backend = key
        app_settings.set_pref("preferred_backend", key)
        modules.globals.execution_providers = hardware.resolve_execution_providers(key)

        # 重置已缓存的模型会话，使新后端立即生效
        reset_face_analyser()
        try:
            import modules.processors.frame.face_swapper as fs
            fs.FACE_SWAPPER = None
        except Exception:
            pass
        try:
            import modules.processors.frame.face_enhancer as fe
            fe.FACE_ENHANCER = None
        except Exception:
            pass
        for mod_name in ("modules.processors.frame.face_enhancer_gpen256", "modules.processors.frame.face_enhancer_gpen512"):
            try:
                mod = sys.modules.get(mod_name)
                if mod is not None and hasattr(mod, "ENHANCER"):
                    mod.ENHANCER = None
            except Exception:
                pass

        self._refresh_backend_badge()
        save_switch_states()
        report = hardware.detect_hardware(preferred_backend=key)
        self.set_status(f"推理加速后端已切换为：{report.active_label}")

    def _on_language_change(self, idx: int) -> None:
        if self._syncing_controls or not (0 <= idx < len(self._lang_codes)):
            return
        code = self._lang_codes[idx]
        modules.globals.lang = code
        app_settings.set_pref("language", code)
        if _LANG is not None:
            _LANG.load_language(code)
        save_switch_states()
        QMessageBox.information(
            self,
            "语言设置已保存",
            f"界面语言已切换为「{SUPPORTED_LANGUAGES.get(code, code)}」，重启软件后全部菜单与界面将按新语言完整生效。",
        )

    def _on_reset_defaults(self) -> None:
        reply = QMessageBox.question(
            self,
            "恢复默认设置",
            "确定要将所有界面模式、性能参数、融合滑块与加速选项恢复为出厂推荐默认值吗？",
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        app_settings.reset_to_defaults()
        modules.globals.execution_providers = hardware.resolve_execution_providers("auto")
        self._syncing_controls = True
        try:
            self._apply_ui_mode(modules.globals.ui_mode)
            if "balanced" in self._preset_keys:
                self.cb_preset.setCurrentIndex(self._preset_keys.index("balanced"))
            if "auto" in self._backend_keys:
                self.cb_backend.setCurrentIndex(self._backend_keys.index("auto"))
            if "zh" in self._lang_codes:
                self.cb_lang.setCurrentIndex(self._lang_codes.index("zh"))
            self.sw_live_mirror.setChecked(bool(modules.globals.live_mirror))
            self.sw_live_resizable.setChecked(bool(modules.globals.live_resizable))
            self.sw_nsfw.setChecked(bool(modules.globals.nsfw_filter))
        finally:
            self._syncing_controls = False
        self._sync_controls_from_globals()
        self._refresh_backend_badge()
        self.set_status("已恢复为推荐默认设置")

    def _open_model_manager(self) -> None:
        from modules.ui_models import ModelManagerDialog
        dlg = ModelManagerDialog(self)
        dlg.exec()

    def _open_wizard(self) -> None:
        from modules.ui_wizard import StartupWizardDialog
        dlg = StartupWizardDialog(
            self,
            open_models_cb=self._open_model_manager,
            get_cameras_cb=get_available_cameras,
        )
        dlg.exec()
        self._refresh_cameras()
        self._refresh_backend_badge()

    def _open_about(self) -> None:
        from modules.ui_about import AboutDialog
        dlg = AboutDialog(self)
        dlg.exec()

    def _ensure_models_interactive(self) -> bool:
        if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
            return True
        if model_dl.are_core_models_ready():
            return True
        reply = QMessageBox.question(
            self,
            "缺少核心 AI 模型",
            "检测到本地尚未下载完整的人脸检测与换脸核心模型（约 600 MB），无法立即运行。\n\n是否现在打开「模型管理」下载或导入离线模型？",
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._open_model_manager()
        return model_dl.are_core_models_ready()

    def _build_image_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(6)

        def panel(title, placeholder, button_text, select, load, allow_video=False):
            group = _MediaGroup(_(title), allow_video)
            group.dropped.connect(load)
            layout = QVBoxLayout(group)
            label = _MediaLabel(_(placeholder), allow_video)
            layout.addWidget(label, 1)
            buttons = QHBoxLayout()
            button = QPushButton(_(button_text))
            button.clicked.connect(select)
            buttons.addWidget(button, 1)
            layout.addLayout(buttons)
            return group, label, button, buttons

        source, self.source_label, self.btn_select_source, buttons = panel(
            "Source Face", "Drop a face image", "Select a face",
            self._on_select_source, self._load_source,
        )
        self.btn_select_source.setToolTip(_("Choose the source face image to swap onto the target"))
        self.btn_random_face = QPushButton("✨")
        self.btn_random_face.setObjectName("icon")
        self.btn_random_face.setFixedSize(40, 30)
        self.btn_random_face.setToolTip(_("Get a random face from thispersondoesnotexist.com"))
        self.btn_random_face.clicked.connect(self._on_random_face)
        buttons.addWidget(self.btn_random_face)

        self.btn_swap = QPushButton("↔")
        self.btn_swap.setObjectName("icon")
        self.btn_swap.setFixedSize(36, 30)
        self.btn_swap.setToolTip(_("Swap source and target images"))
        self.btn_swap.clicked.connect(self._on_swap_paths)

        target, self.target_label, self.btn_select_target, _buttons = panel(
            "Target Face", "Drop an image or video", "Select a target",
            self._on_select_target, self._load_target, allow_video=True,
        )
        self.target_group = target
        self.btn_select_target.setToolTip(_("Choose the target image or video to apply face swap to"))
        row.addWidget(source, 1)
        row.addWidget(self.btn_swap)
        row.addWidget(target, 1)
        return row

    def _switch(self, field, label, tip):
        switch = _Switch(_(label), getattr(modules.globals, field), _(tip))

        def apply(checked):
            setattr(modules.globals, field, checked)
            save_switch_states()

        switch.toggled.connect(apply)
        return switch

    def _build_swapper_card(self) -> QGroupBox:
        card = QGroupBox(_("Face Swapper"))
        layout = QVBoxLayout(card)
        self.swapper_flags_widget = QWidget()
        grid = QGridLayout(self.swapper_flags_widget)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setVerticalSpacing(5)
        layout.addWidget(self.swapper_flags_widget)

        self.sw_map_faces = _Switch(
            _("Map faces"), modules.globals.map_faces,
            _("Manually assign which source face maps to which target face")
        )
        self.sw_map_faces.toggled.connect(self._on_map_faces_toggled)
        self.sw_many_faces = self._switch(
            "many_faces", "Many faces", "Swap every detected face, not just the primary one"
        )
        self.sw_poisson = self._switch(
            "poisson_blend", "Poisson Blend", "Blend face edges smoothly using Poisson blending"
        )
        self.sw_color_fix = self._switch(
            "color_correction", "Fix Blueish Cam", "Fix blue/green color cast from some webcams"
        )
        items = [self.sw_map_faces, self.sw_many_faces, self.sw_poisson, self.sw_color_fix]
        for i, widget in enumerate(items):
            grid.addWidget(widget, i // 2, i % 2)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        self.s_transparency = self._add_slider(
            layout, "Opacity", 100, round(modules.globals.opacity * 100),
            lambda n: self._on_transparency_change(n / 100),
            "Blend between original and swapped face (0% = original, 100% = fully swapped)",
        )
        self.s_transparency.valueChanged.connect(self._style_opacity)
        self._style_opacity(self.s_transparency.value())

        self.sharpness_row_widget = QWidget()
        sharp_layout = QVBoxLayout(self.sharpness_row_widget)
        sharp_layout.setContentsMargins(0, 0, 0, 0)
        self.s_sharpness = self._add_slider(
            sharp_layout, "Sharpness", 50, round(modules.globals.sharpness * 10),
            lambda n: self._on_sharpness_change(n / 10), "Sharpen the enhanced face output",
            display=lambda n: f"{n / 10:.1f}",
        )
        layout.addWidget(self.sharpness_row_widget)
        return card

    def _style_opacity(self, percent: int) -> None:
        color = QColor.fromHsv(round(122 * percent / 100), 145, 207).name()
        self.s_transparency.setStyleSheet(
            f"QSlider::handle:horizontal, QSlider::sub-page:horizontal {{ background: {color}; }}"
        )

    def _build_enhancer_card(self) -> QGroupBox:
        card = QGroupBox(_("Face Enhancer"))
        layout = QHBoxLayout(card)
        label = QLabel(_("Model"))
        label.setMinimumWidth(85)
        layout.addWidget(label)
        self.cb_enhancer = _ComboBox()
        label.setBuddy(self.cb_enhancer)
        self._enhancer_keys = ["None", "GFPGAN", "GPEN-512", "GPEN-256"]
        self.cb_enhancer.addItems([_("None"), "GFPGAN (1024)", "GPEN-512", "GPEN-256"])
        initial = "None"
        if modules.globals.fp_ui.get("face_enhancer", False):
            initial = "GFPGAN"
        elif modules.globals.fp_ui.get("face_enhancer_gpen512", False):
            initial = "GPEN-512"
        elif modules.globals.fp_ui.get("face_enhancer_gpen256", False):
            initial = "GPEN-256"
        self.cb_enhancer.setCurrentIndex(self._enhancer_keys.index(initial))
        self.cb_enhancer.currentIndexChanged.connect(self._on_enhancer_index_change)
        self.cb_enhancer.setToolTip(_("Select a face enhancement model (None = no enhancement)"))
        layout.addWidget(self.cb_enhancer, 1)
        return card

    def _add_slider(self, layout, title, maximum, initial, change, tip, display=lambda n: f"{n}%"):
        row = QHBoxLayout()
        label = QLabel(_(title))
        label.setMinimumWidth(85)
        slider = _Slider(Qt.Orientation.Horizontal)
        label.setToolTip(_(tip))
        slider.setRange(0, maximum)
        slider.setValue(initial)
        slider.setAccessibleName(_(title))
        slider.setToolTip(_(tip))
        value = QLabel(display(initial))
        value.setObjectName("value")
        value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        value.setFixedWidth(40)
        slider.valueChanged.connect(lambda n: value.setText(display(n)))
        slider.valueChanged.connect(change)
        slider.valueChanged.connect(self._schedule_preview)
        row.addWidget(label)
        row.addWidget(slider, 1)
        row.addWidget(value)
        layout.addLayout(row)
        return slider

    def _build_masking_card(self) -> QGroupBox:
        card = QGroupBox(_("Face Masking"))
        layout = QVBoxLayout(card)
        self.s_mouth = self._add_slider(
            layout, "Mouth Mask", 100, 0, self._on_mouth_mask_change,
            "0 = use swapped mouth, 100 = expose original mouth to chin area",
        )
        self.s_mouth.sliderPressed.connect(self._on_mouth_mask_pressed)
        self.s_mouth.sliderReleased.connect(self._on_mouth_mask_released)
        self.s_forehead = self._add_slider(
            layout, "Forehead", 100, round(100 * (1 - modules.globals.forehead_height)),
            self._on_forehead_change, "Move right to keep more of the original hairline and forehead.",
        )
        self.s_forehead.sliderReleased.connect(save_switch_states)
        return card

    def _build_action_card(self) -> QGroupBox:
        card = QGroupBox(_("Video Swapping"))
        layout = QVBoxLayout(card)
        options = QHBoxLayout()
        self.sw_keep_fps = self._switch("keep_fps", "Keep fps", "Output video keeps the original frame rate")
        self.sw_keep_audio = self._switch("keep_audio", "Keep audio", "Copy the audio track to the output")
        self.sw_keep_frames = self._switch("keep_frames", "Keep frames", "Keep extracted frames after processing")
        for option in (self.sw_keep_fps, self.sw_keep_audio, self.sw_keep_frames):
            options.addWidget(option, 1)
        layout.addLayout(options)
        row = QHBoxLayout()
        layout.addLayout(row)
        self.btn_start = QPushButton(_("Start"))
        self.btn_start.setObjectName("primary")
        self.btn_start.setToolTip(_("Begin processing the target image/video with selected face"))
        self.btn_start.clicked.connect(self._on_start)

        self.btn_preview = QPushButton(_("Preview"))
        self.btn_preview.setToolTip(_("Show/hide a preview of the processed output"))
        self.btn_preview.clicked.connect(self._on_toggle_preview)

        row.addWidget(self.btn_start, 1)
        row.addWidget(self.btn_preview, 1)
        return card

    def _build_camera_card(self) -> QGroupBox:
        card = QGroupBox(_("Live Settings"))
        outer = QVBoxLayout(card)
        outer.setSpacing(6)

        cam_row = QHBoxLayout()
        self.cb_camera = _ComboBox()
        self.cb_camera.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.cb_camera.setToolTip(_("Select which camera to use for live mode"))
        self.cb_camera.currentIndexChanged.connect(self._on_camera_change)
        cam_row.addWidget(self.cb_camera, 1)

        self.btn_refresh = QPushButton("⟳")
        self.btn_refresh.setObjectName("icon")
        self.btn_refresh.setFixedSize(36, 30)
        self.btn_refresh.setToolTip(_("Refresh cameras"))
        self.btn_refresh.clicked.connect(self._refresh_cameras)
        cam_row.addWidget(self.btn_refresh)
        outer.addLayout(cam_row)

        self.live_adv_widget = QWidget()
        grid = QGridLayout(self.live_adv_widget)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)

        grid.addWidget(QLabel(_("Resolution:")), 0, 0)
        self.cb_resolution = _ComboBox()
        self._resolution_options = [
            ("640 x 480", (640, 480)),
            ("960 x 540 (qHD)", (960, 540)),
            ("1280 x 720 (HD)", (1280, 720)),
            ("1920 x 1080 (FHD)", (1920, 1080)),
        ]
        for label, _wh in self._resolution_options:
            self.cb_resolution.addItem(label)
        cur = tuple(modules.globals.capture_resolution)
        idx = next((i for i, (_, wh) in enumerate(self._resolution_options) if wh == cur), 0)
        self.cb_resolution.setCurrentIndex(idx)
        self.cb_resolution.currentIndexChanged.connect(self._on_resolution_change)
        self.cb_resolution.setToolTip(_(
            "Requested webcam resolution. Camera may negotiate to its "
            "nearest supported size — actual size printed in console as "
            "'[VideoCapturer] WxH @ FPS'. Applies on next Live start.\n\n"
            "640x480 is native on virtually every webcam and the safest "
            "30fps choice. qHD often works too. HD/FHD typically drop to "
            "~10fps on USB 2.0 webcams due to isochronous bandwidth limits."
        ))
        grid.addWidget(self.cb_resolution, 0, 1)

        grid.addWidget(QLabel(_("Det size:")), 0, 2)
        self.cb_det_size = _ComboBox()
        self._det_size_options = [160, 320, 640]
        for v in self._det_size_options:
            self.cb_det_size.addItem(f"{v} x {v}")
        cur_det = int(getattr(modules.globals, 'det_size', modules.globals.DEFAULT_DET_SIZE))
        if cur_det not in self._det_size_options:
            cur_det = (modules.globals.DEFAULT_DET_SIZE
                       if modules.globals.DEFAULT_DET_SIZE in self._det_size_options
                       else self._det_size_options[-1])
        idx = self._det_size_options.index(cur_det)
        self.cb_det_size.setCurrentIndex(idx)
        self.cb_det_size.currentIndexChanged.connect(self._on_det_size_change)
        self.cb_det_size.setToolTip(_(
            "Face detection input resolution. Lower = faster, less accurate at "
            "distance. Changes take effect on next face analyser init."
        ))
        grid.addWidget(self.cb_det_size, 0, 3)

        self.sw_async_swap = self._switch(
            "live_async_swap", "Async swap",
            "Run the swap model in the background so the live preview stays "
            "responsive when the model is slow (CPU, Apple Silicon, older "
            "GPUs). The face follows the head's position on every frame, but "
            "expressions update only as fast as the model runs — on a slow "
            "CPU the face can lag a second or more behind the preview. "
            "Single-face mode only: not used with Many faces or Map faces.",
        )
        self.sw_show_fps = self._switch("show_fps", "Show FPS", "Display the frame rate in Live")
        toggles = QHBoxLayout()
        toggles.addWidget(self.sw_show_fps, 1)
        toggles.addWidget(self.sw_async_swap, 1)
        grid.addLayout(toggles, 1, 0, 1, 4)
        grid.setColumnStretch(1, 2)
        grid.setColumnStretch(3, 1)
        outer.addWidget(self.live_adv_widget)

        self.btn_live = QPushButton(_("Live"))
        self.btn_live.setObjectName("primary")
        self.btn_live.setMinimumHeight(34)
        self.btn_live.setToolTip(_("Start real-time face swap using webcam"))
        self.btn_live.clicked.connect(self._on_live)
        outer.addWidget(self.btn_live)

        self._refresh_cameras()
        return card

    def _on_camera_change(self, idx: int) -> None:
        if self._syncing_controls:
            return
        if 0 <= idx < len(getattr(self, "_camera_indices", [])):
            app_settings.set_pref("camera_index", self._camera_indices[idx])
            app_settings.set_pref("camera_name", self.cb_camera.currentText())
            save_switch_states()

    def _refresh_cameras(self) -> None:
        was_syncing = self._syncing_controls
        self._syncing_controls = True
        try:
            previous = self.cb_camera.currentText() or str(app_settings.get_pref("camera_name", ""))
            self._camera_indices, names = get_available_cameras()
            self.cb_camera.clear()
            self.cb_camera.addItems(names if self._camera_indices else [_("No cameras found")])
            if previous and previous in names:
                self.cb_camera.setCurrentText(previous)
            self.cb_camera.setEnabled(bool(self._camera_indices))
            self.btn_live.setEnabled(bool(self._camera_indices))
        finally:
            self._syncing_controls = was_syncing

    def _on_resolution_change(self, idx: int) -> None:
        if 0 <= idx < len(self._resolution_options):
            _label, wh = self._resolution_options[idx]
            modules.globals.capture_resolution = wh
            save_switch_states()
            # Pre-translate the static template; append the dynamic size after
            # so the message still participates in localization (update_status
            # only translates whole-string keys).
            update_status(
                _("Capture resolution set (applies on next Live start):")
                + f" {wh[0]}x{wh[1]}"
            )

    def _on_det_size_change(self, idx: int) -> None:
        if 0 <= idx < len(self._det_size_options):
            v = self._det_size_options[idx]
            modules.globals.det_size = v
            reset_face_analyser()
            save_switch_states()
            update_status(
                _("Face detection size set (analyser re-inits on next call):")
                + f" {v}x{v}"
            )

    # ── slot handlers ────────────────────────────────────────────────────

    def set_status(self, text: str) -> None:
        self.statusBar().showMessage(text)
        self.statusBar().setToolTip(text)

    def _on_select_source(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(
            self, _("Select a source image"), _RECENT_SOURCE_DIR or "", _IMAGE_FILE_FILTER,
        )
        if path:
            self._load_source(path)

    def _load_source(self, path: str) -> None:
        global _RECENT_SOURCE_DIR
        try:
            pixmap = render_image_preview(path, THUMBNAIL_SIZE)
        except (OSError, ValueError):
            self.set_status(_("Could not read source image"))
            return
        if _PREVIEW is not None:
            _PREVIEW.hide()
        modules.globals.source_path = path
        _RECENT_SOURCE_DIR = os.path.dirname(path)
        self.source_label.setPixmap(pixmap)

    def _on_select_target(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(
            self, _("Select a target image or video"), _RECENT_TARGET_DIR or "", _MEDIA_FILE_FILTER,
        )
        if path:
            self._load_target(path)

    def _load_target(self, path: str) -> None:
        global _RECENT_TARGET_DIR
        try:
            render = render_video_preview if is_video(path) else render_image_preview
            pixmap = render(path, THUMBNAIL_SIZE)
        except (OSError, ValueError, cv2.error):
            pixmap = None
        if pixmap is None:
            self.set_status(_("Could not read target image or video"))
            return
        if _PREVIEW is not None:
            _PREVIEW.hide()
        modules.globals.target_path = path
        _RECENT_TARGET_DIR = os.path.dirname(path)
        self.target_label.setPixmap(pixmap)

    def _on_random_face(self) -> None:
        if _PREVIEW is not None:
            _PREVIEW.hide()
        try:
            response = requests.get(
                "https://thispersondoesnotexist.com/random-person.jpeg",
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=10,
            )
            response.raise_for_status()
            content_type = response.headers.get("content-type", "")
            if not content_type.startswith("image/"):
                raise ValueError(f"expected an image, got {content_type!r}")
            temp_path = os.path.join(tempfile.gettempdir(), "deep_live_cam_random_face.jpg")
            staging_path = f"{temp_path}.part"
            # Download into a staging file and validate there. Writing straight
            # to temp_path would destroy the image currently in use whenever a
            # later fetch comes back bad, and content-type alone does not prove
            # the bytes decode.
            try:
                with open(staging_path, "wb") as f:
                    f.write(response.content)
                pixmap = render_image_preview(staging_path, THUMBNAIL_SIZE)
                if imread_unicode(staging_path) is None:
                    raise ValueError("downloaded image could not be decoded")
                os.replace(staging_path, temp_path)
            except Exception:
                try:
                    os.remove(staging_path)
                except OSError:
                    pass
                raise
            modules.globals.source_path = temp_path
            self.source_label.setPixmap(pixmap)
        except Exception as exc:
            print(f"Failed to fetch random face: {exc}")

    def _on_swap_paths(self) -> None:
        global _RECENT_SOURCE_DIR, _RECENT_TARGET_DIR
        sp = modules.globals.source_path
        tp = modules.globals.target_path
        if not (sp and tp and is_image(sp) and is_image(tp)):
            return
        modules.globals.source_path, modules.globals.target_path = tp, sp
        _RECENT_SOURCE_DIR = os.path.dirname(tp)
        _RECENT_TARGET_DIR = os.path.dirname(sp)
        if _PREVIEW is not None:
            _PREVIEW.hide()
        self.source_label.setPixmap(render_image_preview(tp, THUMBNAIL_SIZE))
        self.target_label.setPixmap(render_image_preview(sp, THUMBNAIL_SIZE))

    def _on_map_faces_toggled(self, value: bool) -> None:
        modules.globals.map_faces = value
        save_switch_states()
        if not value:
            close_mapper_window()

    def _on_enhancer_index_change(self, idx: int) -> None:
        if 0 <= idx < len(self._enhancer_keys):
            self._on_enhancer_change(self._enhancer_keys[idx])

    def _on_enhancer_change(self, choice: str) -> None:
        key_map = {
            "None": None,
            "GFPGAN": "face_enhancer",
            "GPEN-512": "face_enhancer_gpen512",
            "GPEN-256": "face_enhancer_gpen256",
        }
        for key in ("face_enhancer", "face_enhancer_gpen256", "face_enhancer_gpen512"):
            _update_tumbler(key, False)
        selected = key_map.get(choice)
        if selected:
            _update_tumbler(selected, True)
        save_switch_states()

    def _on_transparency_change(self, value: float) -> None:
        modules.globals.opacity = value
        pct = round(value * 100)
        if pct == 0:
            update_status("Transparency set to 0% - Face swapping disabled.")
        elif pct == 100:
            modules.globals.face_swapper_enabled = True
            update_status("Transparency set to 100%.")
        else:
            modules.globals.face_swapper_enabled = True
            update_status(f"Transparency set to {pct}%")

    def _on_sharpness_change(self, value: float) -> None:
        modules.globals.sharpness = value
        update_status(f"Sharpness set to {value:.1f}")

    def _on_forehead_change(self, percent: int) -> None:
        modules.globals.forehead_height = (100 - percent) / 100
        if not self.s_forehead.isSliderDown():
            save_switch_states()

    def _schedule_preview(self) -> None:
        if _PREVIEW is not None and _PREVIEW.isVisible():
            _PREVIEW.refresh_timer.start()

    def _on_mouth_mask_change(self, value: float) -> None:
        modules.globals.mouth_mask_size = value
        modules.globals.mouth_mask = value > 0
        if value <= 0:
            modules.globals.show_mouth_mask_box = False

    def _on_mouth_mask_pressed(self) -> None:
        if modules.globals.mouth_mask_size > 0:
            modules.globals.show_mouth_mask_box = True

    def _on_mouth_mask_released(self) -> None:
        modules.globals.show_mouth_mask_box = False
        self._schedule_preview()

    def _on_start(self) -> None:
        if not self._ensure_models_interactive():
            return
        if _MAPPER is not None and _MAPPER.isVisible():
            update_status("Please complete pop-up or close it.")
            return
        if modules.globals.map_faces:
            modules.globals.source_target_map = []
            if is_image(modules.globals.target_path):
                update_status("Getting unique faces")
                get_unique_faces_from_target_image()
            elif is_video(modules.globals.target_path):
                update_status("Getting unique faces")
                get_unique_faces_from_target_video()
            if modules.globals.source_target_map:
                _open_mapper_dialog(self._start_cb, modules.globals.source_target_map)
            else:
                update_status("No faces found in target")
        else:
            self._select_output_and_start()

    def _select_output_and_start(self) -> None:
        global _RECENT_OUTPUT_DIR
        if is_image(modules.globals.target_path):
            path, _f = QFileDialog.getSaveFileName(
                self, _("save image output file"),
                os.path.join(_RECENT_OUTPUT_DIR or "", "output.png"),
                _IMAGE_FILE_FILTER,
            )
        elif is_video(modules.globals.target_path):
            path, _f = QFileDialog.getSaveFileName(
                self, _("save video output file"),
                os.path.join(_RECENT_OUTPUT_DIR or "", "output.mp4"),
                _VIDEO_FILE_FILTER,
            )
        else:
            return
        if path:
            modules.globals.output_path = path
            _RECENT_OUTPUT_DIR = os.path.dirname(path)
            self._start_cb()

    def _on_toggle_preview(self) -> None:
        if _PREVIEW is None:
            return
        if _PREVIEW.isVisible():
            _PREVIEW.hide()
        elif modules.globals.source_path and modules.globals.target_path:
            _PREVIEW.init_for_target()
            _PREVIEW.refresh_frame(0)
            _PREVIEW.show()

    def _on_live(self) -> None:
        if not self._ensure_models_interactive():
            return
        idx = self.cb_camera.currentIndex()
        if idx < 0 or idx >= len(self._camera_indices):
            update_status("No camera available")
            return
        camera_index = self._camera_indices[idx]
        if _LIVE_MAPPER is not None and _LIVE_MAPPER.isVisible():
            update_status("Source x Target Mapper is already open.")
            _LIVE_MAPPER.raise_()
            return
        if not modules.globals.map_faces:
            if modules.globals.source_path is None:
                update_status("Please select a source image first")
                if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
                    QMessageBox.information(self, "提示", "请先在上方「源人脸素材」中选择一张清晰的正面人脸照片。")
                return
            from modules.face_analyser import get_face_analyser
            from modules.processors.frame.face_swapper import get_face_swapper
            update_status("正在加载 AI 推理引擎，首次启动可能需要数秒...")
            get_face_analyser()
            get_face_swapper()
            _open_webcam_preview(camera_index)
        else:
            modules.globals.source_target_map = []
            _open_live_mapper_dialog(camera_index, modules.globals.source_target_map)

    def closeEvent(self, event):
        app_settings.set_pref("window_size", [self.width(), self.height()])
        save_switch_states()
        self._destroy_cb()
        event.accept()


def _update_tumbler(var: str, value: bool) -> None:
    modules.globals.fp_ui[var] = value
    save_switch_states()
    # If we're currently in a live preview, refresh frame processors so
    # toggling enhancers takes effect immediately.
    if _WEBCAM_PREVIEW is not None and _WEBCAM_PREVIEW.isVisible():
        get_frame_processors_modules(modules.globals.frame_processors)


# ─── preview window (still-image / video scrub) ──────────────────────────


class PreviewWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("preview")
        self.setWindowTitle(_("Preview"))
        icon_path = paths.get_icon_path()
        if icon_path:
            self.setWindowIcon(QIcon(icon_path))
        self.resize(PREVIEW_DEFAULT_WIDTH, PREVIEW_DEFAULT_HEIGHT)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._image_label = QLabel()
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self._image_label, 1)

        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(0, 0)
        self._slider.valueChanged.connect(self.refresh_frame)
        layout.addWidget(self._slider)
        # Coalesce slider drags so file inference only runs after a pause.
        self.refresh_timer = QTimer(self, interval=150, singleShot=True)
        self.refresh_timer.timeout.connect(self._refresh_visible_frame)

    def _refresh_visible_frame(self) -> None:
        if self.isVisible():
            self.refresh_frame(self._slider.value())

    def init_for_target(self) -> None:
        if is_image(modules.globals.target_path):
            self._slider.hide()
        elif is_video(modules.globals.target_path):
            total = get_video_frame_total(modules.globals.target_path)
            self._slider.setRange(0, max(0, total - 1))
            self._slider.setValue(0)
            self._slider.show()

    def refresh_frame(self, frame_number: int = 0) -> None:
        self.refresh_timer.stop()
        if not (modules.globals.source_path and modules.globals.target_path):
            return
        update_status("Processing...")
        if is_image(modules.globals.target_path):
            temp_frame = imread_unicode(modules.globals.target_path)
        else:
            # The scrubber is zero-based and get_video_frame is one-based.
            temp_frame = get_video_frame(modules.globals.target_path, frame_number + 1)
        if temp_frame is None:
            update_status("Could not read target frame")
            return
        if modules.globals.nsfw_filter and check_and_ignore_nsfw(temp_frame):
            return
        source_frame = imread_unicode(modules.globals.source_path)
        if source_frame is None:
            update_status(
                f"Could not read source image: {modules.globals.source_path}"
            )
            return
        from modules.processors.frame.core import get_frame_processors_modules as _gfpm
        for fp in _gfpm(modules.globals.frame_processors):
            temp_frame = fp.process_frame(get_one_face(source_frame), temp_frame)
        temp_frame = watermark.apply_ai_watermark(temp_frame)
        # Fit to current widget size while preserving aspect ratio.
        h, w = temp_frame.shape[:2]
        bound_w = min(PREVIEW_MAX_WIDTH, max(self.width(), PREVIEW_DEFAULT_WIDTH))
        bound_h = min(PREVIEW_MAX_HEIGHT, max(self.height(), PREVIEW_DEFAULT_HEIGHT))
        ratio = min(bound_w / w, bound_h / h)
        new_size = (max(1, int(w * ratio)), max(1, int(h * ratio)))
        temp_frame = cv2.resize(temp_frame, new_size, interpolation=cv2.INTER_LANCZOS4)
        self._image_label.setPixmap(_bgr_to_qpixmap(temp_frame))
        update_status("Processing succeed!")


# ─── webcam preview window ───────────────────────────────────────────────


class _CaptureWorker(QThread):
    """Reads frames from the camera into a bounded queue. Drops on overflow."""

    def __init__(self, cap, capture_queue: queue.Queue, stop_event: threading.Event):
        super().__init__()
        self._cap = cap
        self._queue = capture_queue
        self._stop = stop_event

    def run(self) -> None:
        while not self._stop.is_set():
            ret, frame = self._cap.read()
            if not ret:
                self._stop.set()
                break
            try:
                self._queue.put_nowait(frame)
            except queue.Full:
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    pass
                try:
                    self._queue.put_nowait(frame)
                except queue.Full:
                    pass


class _ProcessingWorker(QThread):
    """Pulls raw frames, runs detect/swap/enhance, pushes processed frames."""

    def __init__(self, capture_queue, processed_queue, stop_event, camera_fps: float):
        super().__init__()
        self._cq = capture_queue
        self._pq = processed_queue
        self._stop = stop_event
        self._fps = camera_fps

    def run(self) -> None:
        frame_processors = get_frame_processors_modules(modules.globals.frame_processors)
        async_swapper = None
        face_lost_at = None
        source_image = None
        last_source_path = None
        reported_source_error = None
        prev_time = time.time()
        fps_update_interval = 0.5
        frame_count = 0
        fps = 0.0
        det_count = 0
        cached_target_face = None
        cached_many_faces = None
        det_interval = max(1, round(self._fps * 0.08))

        while not self._stop.is_set():
            try:
                frame = self._cq.get(timeout=0.05)
            except queue.Empty:
                continue

            temp_frame = frame
            if modules.globals.live_mirror:
                temp_frame = gpu_flip(temp_frame, 1)

            if not modules.globals.map_faces:
                source_path = modules.globals.source_path
                if not source_path:
                    # Clearing the selection also invalidates cached and
                    # in-flight swaps before processing another frame.
                    source_image = None
                    last_source_path = None
                    reported_source_error = None
                    if async_swapper is not None:
                        async_swapper.clear()
                elif source_path != last_source_path:
                    source_frame = imread_unicode(source_path)
                    if source_frame is None:
                        # Clear the cached path along with the image. It keeps
                        # a source that is only transiently unreadable (still
                        # being written, on a volume that just went away) from
                        # being given up on, and it keeps a bad pick from
                        # sticking: with the path cached, A -> unreadable B -> A
                        # never reloaded A, so swapping stayed off. Retrying
                        # every frame is cheap; the message is reported once per
                        # path so it cannot flood the status line.
                        source_image = None
                        last_source_path = None
                        if reported_source_error != source_path:
                            reported_source_error = source_path
                            update_status(
                                f"Could not read source image: {source_path}"
                            )
                    else:
                        last_source_path = source_path
                        reported_source_error = None
                        source_image = get_one_face(source_frame)

                det_count += 1
                if det_count % det_interval == 0:
                    if modules.globals.many_faces:
                        cached_target_face = None
                        cached_many_faces = detect_many_faces_fast(temp_frame)
                    else:
                        cached_target_face = detect_one_face_fast(temp_frame)
                        cached_many_faces = None

                cached_faces = None
                if cached_many_faces:
                    cached_faces = cached_many_faces
                elif cached_target_face is not None:
                    cached_faces = [cached_target_face]

                # Fast detection skips landmarks. Attach them once per detection
                # cycle while either mask needs them.
                if cached_faces and masking_needs_landmarks():
                    ensure_landmarks(temp_frame, cached_faces)

                for fp in frame_processors:
                    if fp.NAME == "DLC.FACE-ENHANCER":
                        if modules.globals.fp_ui["face_enhancer"]:
                            temp_frame = fp.process_frame(
                                None, temp_frame, detected_faces=cached_faces
                            )
                    elif fp.NAME == "DLC.FACE-ENHANCER-GPEN256":
                        if modules.globals.fp_ui.get("face_enhancer_gpen256", False):
                            temp_frame = fp.process_frame(
                                None, temp_frame, detected_faces=cached_faces
                            )
                    elif fp.NAME == "DLC.FACE-ENHANCER-GPEN512":
                        if modules.globals.fp_ui.get("face_enhancer_gpen512", False):
                            temp_frame = fp.process_frame(
                                None, temp_frame, detected_faces=cached_faces
                            )
                    elif fp.NAME == "DLC.FACE-SWAPPER":
                        swapped_bboxes = []
                        if modules.globals.many_faces and cached_many_faces:
                            result = temp_frame.copy()
                            for t_face in cached_many_faces:
                                result = fp.swap_face(source_image, t_face, result)
                                if hasattr(t_face, "bbox") and t_face.bbox is not None:
                                    swapped_bboxes.append(t_face.bbox.astype(int))
                            temp_frame = result
                        elif cached_target_face is not None:
                            if modules.globals.live_async_swap:
                                if async_swapper is None:
                                    async_swapper = fp.AsyncLiveSwapper()
                                temp_frame = async_swapper.swap(
                                    source_image, cached_target_face, temp_frame
                                )
                            else:
                                temp_frame = fp.swap_face(
                                    source_image, cached_target_face, temp_frame
                                )
                            if (
                                hasattr(cached_target_face, "bbox")
                                and cached_target_face.bbox is not None
                            ):
                                swapped_bboxes.append(cached_target_face.bbox.astype(int))
                        temp_frame = fp.apply_post_processing(temp_frame, swapped_bboxes)
                    else:
                        temp_frame = fp.process_frame(source_image, temp_frame)

                # Once the face has been gone for a while, or async swap is
                # switched off, the last async result is stale.
                if cached_target_face is not None:
                    face_lost_at = None
                elif face_lost_at is None:
                    face_lost_at = time.monotonic()
                if async_swapper is not None and (
                    not modules.globals.live_async_swap
                    or (
                        face_lost_at is not None
                        and time.monotonic() - face_lost_at > ASYNC_SWAP_FACE_LOSS_GRACE_S
                    )
                ):
                    async_swapper.clear()
            else:
                modules.globals.target_path = None
                # Single-face state goes stale while map-faces runs: resume
                # from a fresh detection and a fresh async result.
                cached_target_face = None
                cached_many_faces = None
                if async_swapper is not None:
                    async_swapper.clear()
                for fp in frame_processors:
                    if fp.NAME == "DLC.FACE-ENHANCER":
                        if modules.globals.fp_ui["face_enhancer"]:
                            temp_frame = fp.process_frame_v2(temp_frame)
                    elif fp.NAME in ("DLC.FACE-ENHANCER-GPEN256", "DLC.FACE-ENHANCER-GPEN512"):
                        fp_key = fp.NAME.split(".")[-1].lower().replace("-", "_")
                        if modules.globals.fp_ui.get(fp_key, False):
                            temp_frame = fp.process_frame_v2(temp_frame)
                    else:
                        temp_frame = fp.process_frame_v2(temp_frame)

            current_time = time.time()
            frame_count += 1
            if current_time - prev_time >= fps_update_interval:
                fps = frame_count / (current_time - prev_time)
                frame_count = 0
                prev_time = current_time

            if modules.globals.show_fps:
                cv2.putText(
                    temp_frame, f"FPS: {fps:.1f}", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2,
                )

            temp_frame = watermark.apply_ai_watermark(temp_frame)

            try:
                self._pq.put_nowait(temp_frame)
            except queue.Full:
                try:
                    self._pq.get_nowait()
                except queue.Empty:
                    pass
                try:
                    self._pq.put_nowait(temp_frame)
                except queue.Full:
                    pass

        if async_swapper is not None:
            async_swapper.close()


class WebcamPreviewWindow(QWidget):
    def __init__(self, camera_index: int):
        super().__init__()
        self.setObjectName("preview")
        self.setWindowTitle(_("Live Preview"))
        icon_path = paths.get_icon_path()
        if icon_path:
            self.setWindowIcon(QIcon(icon_path))
        self.resize(PREVIEW_DEFAULT_WIDTH, PREVIEW_DEFAULT_HEIGHT)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._image_label = QLabel()
        self._image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._image_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self._image_label, 1)

        self._camera_failed = False
        try:
            self._cap = VideoCapturer(camera_index)
        except Exception as exc:
            self._camera_failed = True
            update_status("Failed to start camera")
            if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
                QMessageBox.warning(
                    self,
                    "摄像头不可用",
                    f"未能访问所选摄像头：{exc}\n\n请确认设备未拔出、未被其他软件占用，并在主界面点击「刷新摄像头列表」。",
                )
            QTimer.singleShot(0, self.close)
            return

        req_w, req_h = modules.globals.capture_resolution
        if not self._cap.start(req_w, req_h, 60):
            self._camera_failed = True
            update_status("Failed to start camera")
            if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
                QMessageBox.warning(
                    self,
                    "摄像头启动失败",
                    "无法打开所选摄像头。\n\n常见原因：\n1. 摄像头正被微信/QQ/腾讯会议/OBS/浏览器等程序占用；\n2. 系统摄像头权限未开启；\n3. 尝试降低「采集分辨率」或点击刷新摄像头后重试。",
                )
            QTimer.singleShot(0, self.close)
            return

        camera_fps = self._cap.actual_fps
        print(
            f"[webcam] Camera running at {self._cap.actual_width}x"
            f"{self._cap.actual_height}@{camera_fps:.0f}fps"
        )

        self._capture_queue: queue.Queue = queue.Queue(maxsize=2)
        self._processed_queue: queue.Queue = queue.Queue(maxsize=2)
        self._stop_event = threading.Event()

        self._capture_worker = _CaptureWorker(
            self._cap, self._capture_queue, self._stop_event
        )
        self._processing_worker = _ProcessingWorker(
            self._capture_queue, self._processed_queue, self._stop_event, camera_fps
        )
        self._capture_worker.start()
        self._processing_worker.start()

        # Poll at ~2x camera fps so we never block but also don't burn CPU.
        poll_ms = max(1, min(16, int(500 / max(camera_fps, 1))))
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(poll_ms)

    def _tick(self) -> None:
        if self._stop_event.is_set():
            if not getattr(self, "_closing_by_user", False):
                update_status("摄像头已断开或停止输出，实时预览已安全关闭")
            self.close()
            return
        try:
            bgr_frame = self._processed_queue.get_nowait()
        except queue.Empty:
            return
        bgr_frame = fit_image_to_size(bgr_frame, self.width(), self.height())
        self._image_label.setPixmap(_bgr_to_qpixmap(bgr_frame))

    def closeEvent(self, event) -> None:
        self._closing_by_user = True
        # __init__ can bail out before these exist (e.g. the camera fails to open),
        # and closeEvent still runs.
        stop_event = getattr(self, "_stop_event", None)
        if stop_event is not None:
            stop_event.set()
        timer = getattr(self, "_timer", None)
        if timer is not None:
            try:
                timer.stop()
            except Exception:
                pass
        # Shutdown has to actually complete. Qt aborts the process when a
        # running QThread is destroyed, and holding a straggler in a module
        # global only moves that abort to interpreter exit. Both loops re-check
        # the stop flag between bounded operations (a camera read, a 50ms queue
        # get, one inference), so waiting terminates; a first-time model load
        # is simply slow, which is what the grace period absorbs quietly.
        for name in ("_capture_worker", "_processing_worker"):
            worker = getattr(self, name, None)
            if worker is None:
                continue
            if not worker.wait(WORKER_SHUTDOWN_GRACE_MS):
                print(
                    f"[webcam] still waiting for {name[1:]} to stop...",
                    flush=True,
                )
                worker.wait()
        # Only now: releasing the capture while the capture thread could still
        # be inside cap.read() is not safe.
        cap = getattr(self, "_cap", None)
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass
        global _WEBCAM_PREVIEW
        if _WEBCAM_PREVIEW is self:
            _WEBCAM_PREVIEW = None
        event.accept()


def _open_webcam_preview(camera_index: int) -> None:
    global _WEBCAM_PREVIEW
    if _WEBCAM_PREVIEW is not None:
        _WEBCAM_PREVIEW.close()
    _WEBCAM_PREVIEW = WebcamPreviewWindow(camera_index)
    _WEBCAM_PREVIEW.show()


# ─── mapper dialogs (image/video + live) ────────────────────────────────


def _make_thumb(cv2_img: np.ndarray) -> QPixmap:
    rgb = gpu_cvt_color(cv2_img, cv2.COLOR_BGR2RGB)
    size = MAPPER_PREVIEW_SIZE - 6
    image = ImageOps.contain(Image.fromarray(rgb), (size, size), Image.LANCZOS)
    return _pil_to_qpixmap(image)


def _mapped_face(item: dict, kind: str, row: int) -> QLabel:
    label = QLabel(f"{kind[0].upper()}-{row}")
    label.setFixedSize(MAPPER_PREVIEW_SIZE, MAPPER_PREVIEW_SIZE)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setObjectName("mappedFace")
    if kind in item:
        label.setPixmap(_make_thumb(item[kind]["cv2"]))
    return label


class MapperDialog(QDialog):
    """Source × Target mapper for image / video processing."""

    def __init__(self, start_cb: Callable, mapping: list):
        super().__init__(_MAIN)
        self._start_cb = start_cb
        self._map = mapping
        self.setWindowTitle(_("Source x Target Mapper"))
        self.resize(POPUP_WIDTH, min(POPUP_HEIGHT, self.screen().availableGeometry().height() - 64))
        layout = QVBoxLayout(self)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        layout.addWidget(self._scroll, 1)

        self._status = QLabel("")
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._status)

        btn_submit = QPushButton(_("Submit"))
        btn_submit.setObjectName("primary")
        btn_submit.clicked.connect(self._on_submit)
        layout.addWidget(btn_submit, alignment=Qt.AlignmentFlag.AlignCenter)

        self._rebuild()

    def set_status(self, text: str) -> None:
        self._status.setText(_(text))

    def _rebuild(self) -> None:
        body = QWidget()
        body.setObjectName("mapper")
        grid = QGridLayout(body)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        for item in self._map:
            row = item["id"]
            btn = QPushButton(_("Select source image"))
            btn.setFixedWidth(200)
            btn.clicked.connect(lambda _c, n=row: self._select_source(n))
            grid.addWidget(btn, row, 0)

            grid.addWidget(_mapped_face(item, "source", row), row, 1)

            x_label = QLabel("×")
            x_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(x_label, row, 2)

            grid.addWidget(_mapped_face(item, "target", row), row, 3)

        grid.setRowStretch(grid.rowCount(), 1)
        self._scroll.setWidget(body)

    def _select_source(self, row: int) -> None:
        path, _f = QFileDialog.getOpenFileName(
            self, _("select an source image"),
            _RECENT_SOURCE_DIR or "",
            _IMAGE_FILE_FILTER,
        )
        if not path:
            return
        cv2_img = imread_unicode(path)
        face = get_one_face(cv2_img)
        if face is None:
            self.set_status("Face could not be detected in last upload!")
            return
        x_min, y_min, x_max, y_max = face["bbox"]
        self._map[row]["source"] = {
            "cv2": cv2_img[int(y_min):int(y_max), int(x_min):int(x_max)],
            "face": face,
        }
        self._rebuild()

    def _on_submit(self) -> None:
        if has_valid_map():
            self.accept()
            _MAIN._select_output_and_start()
        else:
            self.set_status("Atleast 1 source with target is required!")


class LiveMapperDialog(QDialog):
    """Source × Target mapper for live webcam mode."""

    def __init__(self, camera_index: int, mapping: list):
        super().__init__(_MAIN)
        self._camera_index = camera_index
        self._map = mapping
        self.setWindowTitle(_("Source x Target Mapper"))
        self.resize(POPUP_LIVE_WIDTH, min(POPUP_LIVE_HEIGHT, self.screen().availableGeometry().height() - 64))
        layout = QVBoxLayout(self)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        layout.addWidget(self._scroll, 1)

        self._status = QLabel("")
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._status)

        btn_row = QHBoxLayout()
        for text, slot in (
            (_("Add"), self._on_add),
            (_("Clear"), self._on_clear),
            (_("Submit"), self._on_submit),
        ):
            b = QPushButton(text)
            if slot == self._on_submit:
                b.setObjectName("primary")
            b.clicked.connect(slot)
            btn_row.addWidget(b)
        layout.addLayout(btn_row)

        self._rebuild()

    def set_status(self, text: str) -> None:
        self._status.setText(_(text))

    def _rebuild(self) -> None:
        body = QWidget()
        body.setObjectName("mapper")
        grid = QGridLayout(body)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        for item in self._map:
            row = item["id"]
            btn_s = QPushButton(_("Select source image"))
            btn_s.setFixedWidth(200)
            btn_s.clicked.connect(lambda _c, n=row: self._select_face(n, "source"))
            grid.addWidget(btn_s, row, 0)

            grid.addWidget(_mapped_face(item, "source", row), row, 1)

            x_label = QLabel("×")
            x_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(x_label, row, 2)

            btn_t = QPushButton(_("Select target image"))
            btn_t.setFixedWidth(200)
            btn_t.clicked.connect(lambda _c, n=row: self._select_face(n, "target"))
            grid.addWidget(btn_t, row, 3)

            grid.addWidget(_mapped_face(item, "target", row), row, 4)

        grid.setRowStretch(grid.rowCount(), 1)
        self._scroll.setWidget(body)

    def _select_face(self, row: int, kind: str) -> None:
        path, _f = QFileDialog.getOpenFileName(
            self, _("select an source image"),
            _RECENT_SOURCE_DIR or "",
            _IMAGE_FILE_FILTER,
        )
        if not path:
            return
        cv2_img = imread_unicode(path)
        face = get_one_face(cv2_img)
        if face is None:
            self.set_status("Face could not be detected in last upload!")
            return
        x_min, y_min, x_max, y_max = face["bbox"]
        self._map[row][kind] = {
            "cv2": cv2_img[int(y_min):int(y_max), int(x_min):int(x_max)],
            "face": face,
        }
        self._rebuild()

    def _on_add(self) -> None:
        add_blank_map()
        self._rebuild()
        self.set_status("Please provide mapping!")

    def _on_clear(self) -> None:
        for item in self._map:
            item.pop("source", None)
            item.pop("target", None)
        self._rebuild()
        self.set_status("All mappings cleared!")

    def _on_submit(self) -> None:
        if has_valid_map():
            simplify_maps()
            self.set_status("Mappings successfully submitted!")
            self.accept()
            _open_webcam_preview(self._camera_index)
        else:
            self.set_status("At least 1 source with target is required!")


def _open_mapper_dialog(start_cb: Callable, mapping: list) -> None:
    global _MAPPER
    close_mapper_window()
    _MAPPER = MapperDialog(start_cb, mapping)
    _MAPPER.show()


def _open_live_mapper_dialog(camera_index: int, mapping: list) -> None:
    global _LIVE_MAPPER
    close_mapper_window()
    _LIVE_MAPPER = LiveMapperDialog(camera_index, mapping)
    _LIVE_MAPPER.show()


def close_mapper_window() -> None:
    global _MAPPER, _LIVE_MAPPER
    if _MAPPER is not None:
        _MAPPER.close()
        _MAPPER = None
    if _LIVE_MAPPER is not None:
        _LIVE_MAPPER.close()
        _LIVE_MAPPER = None


# ─── entry point ─────────────────────────────────────────────────────────


def _close_live_windows() -> None:
    """Close every window that owns worker threads, so the threads stop."""
    for win in (_WEBCAM_PREVIEW, _LIVE_MAPPER):
        if win is None:
            continue
        try:
            win.close()
        except Exception:
            pass


class _Window:
    """Thin wrapper exposing .mainloop() for core.py compatibility."""

    def __init__(self, app: QApplication, main_window: MainWindow):
        self._app = app
        self._main = main_window

    def mainloop(self) -> None:
        self._main.show()
        self._app.exec()


def _show_friendly_error_dialog(title: str, message: str) -> None:
    box = QMessageBox(_MAIN)
    box.setIcon(QMessageBox.Icon.Warning)
    box.setWindowTitle(title)
    box.setText(message)
    btn_logs = box.addButton("打开日志目录", QMessageBox.ButtonRole.ActionRole)
    box.addButton("确定", QMessageBox.ButtonRole.AcceptRole)
    box.exec()
    if box.clickedButton() == btn_logs:
        QDesktopServices.openUrl(QUrl.fromLocalFile(paths.get_logs_dir()))


def init(
    start: Callable[[], None], destroy: Callable[[], None], lang: str
) -> _Window:
    global _APP, _MAIN, _PREVIEW, _LANG, _BRIDGE

    _LANG = LanguageManager(lang or "zh")
    if QApplication.instance() is None:
        _APP = QApplication(sys.argv)
    else:
        _APP = QApplication.instance()
    _APP.setApplicationName(modules.metadata.name)
    _APP.setApplicationVersion(modules.metadata.version)
    _APP.setStyle("Fusion")
    _APP.setStyleSheet(QSS)
    icon_path = paths.get_icon_path()
    if icon_path:
        _APP.setWindowIcon(QIcon(icon_path))

    is_interactive = os.environ.get("QT_QPA_PLATFORM") != "offscreen"
    splash = None
    if is_interactive:
        from modules.ui_splash import BrandSplashScreen
        splash = BrandSplashScreen()
        splash.show()
        splash.set_stage("正在初始化硬件加速与本地配置...")
        _APP.processEvents()

    _BRIDGE = _UIBridge()

    def _destroy_with_cleanup(*args, **kwargs):
        _close_live_windows()
        return destroy(*args, **kwargs)

    _MAIN = MainWindow(start, _destroy_with_cleanup)
    _PREVIEW = PreviewWindow()

    _BRIDGE.statusChanged.connect(_MAIN.set_status)
    _BRIDGE.errorRaised.connect(_show_friendly_error_dialog)
    log_setup.set_ui_error_handler(lambda title, msg: _BRIDGE.errorRaised.emit(title, msg))

    if splash is not None:
        splash.set_stage("加载完成，正在进入主界面...")
        splash.finish(_MAIN)

    if is_interactive and not app_settings.get_pref("first_run_completed", False):
        QTimer.singleShot(200, _MAIN._open_wizard)

    return _Window(_APP, _MAIN)
