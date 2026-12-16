#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「AI直播」(AIzb) 主程序启动入口。"""

import os
import sys

if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8", errors="replace")
elif hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8", errors="replace")
elif hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from modules.paths import ensure_bundled_binaries_on_path, get_app_dir, get_bundle_dir

# 将内置 ffmpeg/ffprobe 路径前置加入 PATH
ensure_bundled_binaries_on_path()

# 在 Windows 上设置独立 AppUserModelID，确保任务栏图标与分组正确显示
if sys.platform == "win32":
    try:
        import ctypes
        import modules.metadata as _meta
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(_meta.app_user_model_id)
    except Exception:
        pass

    # 注册 NVIDIA CUDA 12 / OpenVINO / 应用内置动态库目录（兼容开发环境与 PyInstaller 打包环境）
    _candidate_dirs = []
    _site_packages = os.path.join(sys.prefix, "Lib", "site-packages")
    _bundle_dir = get_bundle_dir()
    _app_dir = get_app_dir()
    _candidate_dirs.extend([_app_dir, _bundle_dir, os.path.join(_app_dir, "_internal")])

    for _root in (_app_dir, _bundle_dir, os.path.join(_app_dir, "_internal"), _site_packages):
        _nvidia_dir = os.path.join(_root, "nvidia")
        if os.path.isdir(_nvidia_dir):
            for _pkg in os.listdir(_nvidia_dir):
                _bin_dir = os.path.join(_nvidia_dir, _pkg, "bin")
                if os.path.isdir(_bin_dir):
                    _candidate_dirs.append(_bin_dir)
                _lib_dir = os.path.join(_nvidia_dir, _pkg, "lib")
                if os.path.isdir(_lib_dir):
                    _candidate_dirs.append(_lib_dir)
        _torch_lib = os.path.join(_root, "torch", "lib")
        if os.path.isdir(_torch_lib):
            _candidate_dirs.append(_torch_lib)

    _dll_handles = []
    for _d in reversed(_candidate_dirs):
        if os.path.isdir(_d):
            os.environ["PATH"] = _d + os.pathsep + os.environ.get("PATH", "")
            try:
                _dll_handles.append(os.add_dll_directory(_d))
            except OSError:
                pass

    try:
        from onnxruntime.tools.add_openvino_win_libs import add_openvino_libs_to_path  # type: ignore[import-untyped]
        add_openvino_libs_to_path()
    except (ImportError, FileNotFoundError, SystemExit):
        pass

if sys.platform.startswith("linux"):
    import ctypes
    import glob
    import sysconfig

    _nvidia_dir = os.path.join(sysconfig.get_path("purelib"), "nvidia")
    if os.path.isdir(_nvidia_dir):
        for _pkg in os.listdir(_nvidia_dir):
            _lib_dir = os.path.join(_nvidia_dir, _pkg, "lib")
            if not os.path.isdir(_lib_dir):
                continue
            _ldp = os.environ.get("LD_LIBRARY_PATH", "")
            if _lib_dir not in _ldp.split(os.pathsep):
                os.environ["LD_LIBRARY_PATH"] = _lib_dir + (os.pathsep + _ldp if _ldp else "")
            for _so in sorted(glob.glob(os.path.join(_lib_dir, "lib*.so*"))):
                try:
                    ctypes.CDLL(_so, mode=ctypes.RTLD_GLOBAL)
                except OSError:
                    pass

from modules.logging_setup import install_global_exception_hooks, setup_logging
setup_logging()
install_global_exception_hooks()

from modules import platform_info
platform_info.print_banner()

from modules import core

if __name__ == "__main__":
    core.run()
