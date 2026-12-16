# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for AI直播 (Windows DirectML / CUDA editions)."""

import os
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

ROOT_DIR = os.path.abspath(os.path.join(SPECPATH, "..", ".."))
VARIANT = os.environ.get("AIZB_VARIANT", "dml").lower()
BIN_STAGE = os.environ.get("AIZB_BIN_STAGE", "")

datas = [
    (os.path.join(ROOT_DIR, "locales"), "locales"),
    (os.path.join(ROOT_DIR, "assets"), "assets"),
    (os.path.join(ROOT_DIR, "LICENSE"), "."),
]
datas += collect_data_files("certifi")
datas += collect_data_files("insightface")

binaries = []
binaries += collect_dynamic_libs("onnxruntime")

if BIN_STAGE and os.path.isdir(BIN_STAGE):
    for fn in os.listdir(BIN_STAGE):
        full = os.path.join(BIN_STAGE, fn)
        if os.path.isfile(full):
            binaries.append((full, "."))

hiddenimports = [
    "modules.paths",
    "modules.settings",
    "modules.hardware",
    "modules.presets",
    "modules.watermark",
    "modules.logging_setup",
    "modules.ui_splash",
    "modules.ui_wizard",
    "modules.ui_models",
    "modules.ui_about",
    "modules.processors.frame.face_swapper",
    "modules.processors.frame.face_enhancer",
    "modules.processors.frame.face_enhancer_gpen256",
    "modules.processors.frame.face_enhancer_gpen512",
    "pygrabber",
    "pygrabber.dshow_graph",
    "comtypes",
    "cv2_enumerate_cameras",
]
hiddenimports += collect_submodules("insightface")

excludes = [
    "tkinter",
    "matplotlib",
    "PySide6.QtWebEngine",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtCharts",
    "PySide6.QtPdf",
    "PySide6.QtMultimedia",
    "torch",
    "torchvision",
    "tensorflow",
    "keras",
]

a = Analysis(
    [os.path.join(ROOT_DIR, "run.py")],
    pathex=[ROOT_DIR],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AI直播",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=os.path.join(ROOT_DIR, "assets", "icons", "aizb.ico"),
    version=os.path.join(SPECPATH, "version_info.txt"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="AI直播",
)
