# -*- coding: utf-8 -*-
"""「AI直播」(AIzb) 图形化模型管理与离线导入窗口。"""
from __future__ import annotations

import os
import threading
from typing import Dict, List, Optional

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from modules.model_downloader import (
    MODEL_MANIFEST,
    ensure_model,
    import_offline_models,
    verify_model,
)
from modules.paths import get_icon_path, get_models_dir
from modules.settings import get_pref, save_settings, set_pref


def _fmt_size(num_bytes: int) -> str:
    mb = num_bytes / (1024 * 1024)
    return f"{mb:.1f} MB"


class _DownloadWorker(QThread):
    progress = Signal(str, int, int, float)  # model_name, downloaded, total, speed_bps
    finished_all = Signal(bool, str)

    def __init__(self, model_names: List[str], prefer_mirror: bool) -> None:
        super().__init__()
        self._names = model_names
        self._prefer_mirror = prefer_mirror
        self.cancel_event = threading.Event()

    def run(self) -> None:
        for name in self._names:
            if self.cancel_event.is_set():
                self.finished_all.emit(False, "下载已暂停/取消（已支持断点续传，下次可继续）。")
                return
            res = ensure_model(
                name,
                quiet=True,
                prefer_mirror=self._prefer_mirror,
                progress_cb=lambda d, t, s, n=name: self.progress.emit(n, d, t, s),
                cancel_event=self.cancel_event,
            )
            if res is None:
                if self.cancel_event.is_set():
                    self.finished_all.emit(False, "下载已暂停/取消。")
                else:
                    self.finished_all.emit(
                        False,
                        f"下载 {os.path.basename(name)} 失败。可勾选「优先使用国内镜像源」后重试，或点击「导入离线模型」。",
                    )
                return
        self.finished_all.emit(True, "所选模型全部下载并校验完成！")


class ModelManagerDialog(QDialog):
    """图形化模型检查、断点续传下载、SHA-256 校验与离线导入界面。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("AI直播 — 模型管理与离线导入")
        icon_path = get_icon_path()
        if icon_path:
            self.setWindowIcon(QIcon(icon_path))
        self.resize(780, 560)

        self._worker: Optional[_DownloadWorker] = None
        self._ordered_keys: List[str] = list(MODEL_MANIFEST.keys())
        self._row_actions: Dict[str, QPushButton] = {}

        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        top_info = QLabel(
            f"模型目录：<code>{get_models_dir()}</code> &nbsp;|&nbsp; "
            "支持断点续传、国内镜像加速及离线模型目录一键导入。"
        )
        top_info.setWordWrap(True)
        layout.addWidget(top_info)

        self._table = QTableWidget(len(self._ordered_keys), 5)
        self._table.setHorizontalHeaderLabels(["模型名称", "用途", "大小", "状态", "操作"])
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self._table, 1)

        self._chk_mirror = QCheckBox("优先使用国内镜像源 (hf-mirror.com)")
        self._chk_mirror.setChecked(get_pref("mirror_source", "hf") == "hf_mirror")
        self._chk_mirror.toggled.connect(self._on_mirror_toggled)
        layout.addWidget(self._chk_mirror)

        prog_row = QHBoxLayout()
        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._lbl_prog = QLabel("就绪")
        self._lbl_prog.setMinimumWidth(260)
        prog_row.addWidget(self._progress, 1)
        prog_row.addWidget(self._lbl_prog)
        layout.addLayout(prog_row)

        btn_row = QHBoxLayout()
        self._btn_dl_required = QPushButton("一键下载全部必需模型")
        self._btn_dl_required.setObjectName("primary")
        self._btn_dl_required.clicked.connect(self._download_required)

        self._btn_cancel = QPushButton("暂停/取消下载")
        self._btn_cancel.setEnabled(False)
        self._btn_cancel.clicked.connect(self._cancel_download)

        self._btn_verify = QPushButton("校验全部模型")
        self._btn_verify.clicked.connect(lambda: self.refresh_table(check_hash=True))

        self._btn_import = QPushButton("导入离线模型目录")
        self._btn_import.clicked.connect(self._import_offline)

        self._btn_open_dir = QPushButton("打开模型目录")
        self._btn_open_dir.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(get_models_dir()))
        )

        btn_close = QPushButton("关闭")
        btn_close.clicked.connect(self.accept)

        for b in (
            self._btn_dl_required,
            self._btn_cancel,
            self._btn_verify,
            self._btn_import,
            self._btn_open_dir,
            btn_close,
        ):
            btn_row.addWidget(b)
        layout.addLayout(btn_row)

        self.refresh_table(check_hash=False)

    def _on_mirror_toggled(self, checked: bool) -> None:
        set_pref("mirror_source", "hf_mirror" if checked else "hf")
        save_settings()

    def refresh_table(self, check_hash: bool = False) -> None:
        if check_hash:
            self._lbl_prog.setText("正在执行 SHA-256 完整性校验...")
        for row, key in enumerate(self._ordered_keys):
            spec = MODEL_MANIFEST[key]
            ok, status_text = verify_model(key, check_hash=check_hash)

            cat_label = {
                "required": "核心必需",
                "detector_pack": "核心必需",
                "enhancer": "高清修复（可选）",
                "swap_alt": "备选模型",
            }.get(spec.category, "扩展")

            item_name = QTableWidgetItem(spec.title)
            item_name.setToolTip(f"{spec.name}\n{spec.description}")
            self._table.setItem(row, 0, item_name)
            self._table.setItem(row, 1, QTableWidgetItem(cat_label))
            self._table.setItem(row, 2, QTableWidgetItem(_fmt_size(spec.size)))

            stat_item = QTableWidgetItem(status_text)
            if ok:
                stat_item.setForeground(Qt.GlobalColor.green)
            elif status_text == "文件损坏":
                stat_item.setForeground(Qt.GlobalColor.red)
            else:
                stat_item.setForeground(Qt.GlobalColor.yellow)
            self._table.setItem(row, 3, stat_item)

            btn = QPushButton("重新校验" if ok else ("修复下载" if status_text == "文件损坏" else "下载"))
            btn.setEnabled(self._worker is None or not self._worker.isRunning())
            btn.clicked.connect(lambda _c=False, k=key: self._start_download([k]))
            self._table.setCellWidget(row, 4, btn)
            self._row_actions[key] = btn

        if check_hash:
            self._lbl_prog.setText("全部模型校验完成")

    def _download_required(self) -> None:
        missing = [
            k for k in self._ordered_keys
            if MODEL_MANIFEST[k].category in ("required", "detector_pack")
            and not verify_model(k, check_hash=False)[0]
        ]
        if not missing:
            QMessageBox.information(self, "提示", "所有核心必需模型均已就绪，无需重复下载！")
            return
        self._start_download(missing)

    def _start_download(self, keys: List[str]) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self._btn_dl_required.setEnabled(False)
        self._btn_cancel.setEnabled(True)
        for btn in self._row_actions.values():
            btn.setEnabled(False)
        self._progress.setValue(0)
        self._lbl_prog.setText(f"准备下载 {len(keys)} 个模型...")

        self._worker = _DownloadWorker(keys, prefer_mirror=self._chk_mirror.isChecked())
        self._worker.progress.connect(self._on_progress)
        self._worker.finished_all.connect(self._on_finished)
        self._worker.start()

    def _cancel_download(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel_event.set()
            self._btn_cancel.setEnabled(False)
            self._lbl_prog.setText("正在停止下载并保留断点进度...")

    def _on_progress(self, name: str, downloaded: int, total: int, speed_bps: float) -> None:
        pct = int(downloaded * 100 / total) if total > 0 else 0
        self._progress.setValue(min(100, pct))
        speed_mb = speed_bps / (1024 * 1024)
        short = os.path.basename(name)
        self._lbl_prog.setText(
            f"{short}: {_fmt_size(downloaded)} / {_fmt_size(total)} ({speed_mb:.2f} MB/s)"
        )

    def _on_finished(self, ok: bool, msg: str) -> None:
        self._btn_dl_required.setEnabled(True)
        self._btn_cancel.setEnabled(False)
        self._lbl_prog.setText(msg)
        if ok:
            self._progress.setValue(100)
        self.refresh_table(check_hash=False)
        if not ok and "取消" not in msg:
            QMessageBox.warning(self, "下载提示", msg)

    def _import_offline(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "选择包含离线模型文件的文件夹")
        if not folder:
            return
        imported, invalid = import_offline_models(folder)
        self.refresh_table(check_hash=False)
        QMessageBox.information(
            self,
            "离线导入结果",
            f"成功导入并校验通过：{imported} 个模型文件\n跳过不匹配或损坏文件：{invalid} 个",
        )

    def closeEvent(self, event) -> None:
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel_event.set()
            self._worker.wait(5000)
        super().closeEvent(event)
