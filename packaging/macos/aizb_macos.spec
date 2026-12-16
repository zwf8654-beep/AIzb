# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for AI直播 (macOS Apple Silicon ARM64)."""

import os
import plistlib
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

ROOT_DIR = os.path.abspath(os.path.join(SPECPATH, "..", ".."))
BIN_STAGE = os.environ.get("AIZB_BIN_STAGE", "")
with open(os.path.join(SPECPATH, "Info.plist"), "rb") as _plist_fp:
    INFO_PLIST_DICT = plistlib.load(_plist_fp)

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
    target_arch="arm64",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="AI直播",
)

app = BUNDLE(
    coll,
    name="AI直播.app",
    icon=os.path.join(ROOT_DIR, "assets", "icons", "aizb.icns"),
    bundle_identifier="com.aizb.desktop",
    info_plist=INFO_PLIST_DICT,
)
