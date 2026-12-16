# -*- coding: utf-8 -*-
"""「AI直播」(AIzb) 统一路径解析与只读/可写目录隔离模块。

设计原则：
1. 打包后（PyInstaller）只读资源目录（assets、locales）位于 ``sys._MEIPASS``；
2. 用户运行期可写数据（config.json、logs、models、temp）在标准安装模式下存放在系统
   可写目录（Windows: ``%LOCALAPPDATA%\\AIzb``，macOS: ``~/Library/Application Support/AIzb``），
   避免因安装到只读目录（如 Program Files 或 .app）导致启动或写入失败；
3. 绿色免安装版若在程序同级目录放置 ``portable.flag`` 文件且目录可写，则自动启用便携模式，
   所有数据、模型与日志均存放在程序同级目录下；
4. 源码直接运行（开发模式）时，默认沿用项目根目录下的 ``models/``，配置与日志放在项目
   根目录下或 ``AIZB_DATA_DIR`` 指定目录，方便开发与测试隔离。
"""
from __future__ import annotations

import os
import platform
import shutil
import sys
from typing import Optional


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def get_bundle_dir() -> str:
    """返回只读内置资源目录（源码根目录或 PyInstaller _MEIPASS）。"""
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        return os.path.abspath(str(sys._MEIPASS))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_app_dir() -> str:
    """返回可执行文件所在目录（源码模式下为项目根目录）。"""
    if is_frozen():
        return os.path.dirname(os.path.abspath(sys.executable))
    return get_bundle_dir()


def _is_dir_writable(path: str) -> bool:
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, ".write_test.tmp")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        return True
    except OSError:
        return False


def is_portable_mode() -> bool:
    """判断是否启用绿色便携模式。"""
    if os.environ.get("AIZB_PORTABLE") == "1":
        return True
    app_dir = get_app_dir()
    if os.path.isfile(os.path.join(app_dir, "portable.flag")):
        return _is_dir_writable(app_dir)
    if not is_frozen():
        return True
    return False


def get_user_data_dir() -> str:
    """返回可写用户数据目录（可通过环境变量 AIZB_DATA_DIR 覆盖）。"""
    override = os.environ.get("AIZB_DATA_DIR")
    if override:
        os.makedirs(override, exist_ok=True)
        return os.path.abspath(override)

    if is_portable_mode():
        data_dir = get_app_dir()
        os.makedirs(data_dir, exist_ok=True)
        return data_dir

    system = platform.system()
    if system == "Windows":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~\\AppData\\Local")
        data_dir = os.path.join(base, "AIzb")
    elif system == "Darwin":
        data_dir = os.path.expanduser("~/Library/Application Support/AIzb")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        data_dir = os.path.join(base, "AIzb")

    os.makedirs(data_dir, exist_ok=True)
    return data_dir


def get_models_dir() -> str:
    """返回可写模型目录（若用户配置/环境变量覆盖则优先）。"""
    override = os.environ.get("AIZB_MODELS_DIR")
    if override:
        os.makedirs(override, exist_ok=True)
        return os.path.abspath(override)
    models_dir = os.path.join(get_user_data_dir(), "models")
    os.makedirs(models_dir, exist_ok=True)
    return models_dir


def get_logs_dir() -> str:
    logs_dir = os.path.join(get_user_data_dir(), "logs")
    os.makedirs(logs_dir, exist_ok=True)
    return logs_dir


def get_temp_root_dir() -> str:
    temp_dir = os.path.join(get_user_data_dir(), "temp")
    os.makedirs(temp_dir, exist_ok=True)
    return temp_dir


def get_config_path() -> str:
    return os.path.join(get_user_data_dir(), "config.json")


def get_locales_dir() -> str:
    return os.path.join(get_bundle_dir(), "locales")


def get_assets_dir() -> str:
    return os.path.join(get_bundle_dir(), "assets")


def get_asset_path(*parts: str) -> str:
    return os.path.join(get_assets_dir(), *parts)


def get_icon_path() -> Optional[str]:
    """返回适配当前平台的最佳主图标路径。"""
    system = platform.system()
    candidates = []
    if system == "Windows":
        candidates = [
            get_asset_path("icons", "aizb.ico"),
            get_asset_path("icons", "aizb.png"),
        ]
    elif system == "Darwin":
        candidates = [
            get_asset_path("icons", "aizb.png"),
            get_asset_path("icons", "aizb.icns"),
        ]
    else:
        candidates = [get_asset_path("icons", "aizb.png")]

    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def resolve_binary(name: str) -> Optional[str]:
    """查找内置或系统工具（如 ffmpeg / ffprobe）。"""
    exe = f"{name}.exe" if platform.system() == "Windows" and not name.endswith(".exe") else name
    search_dirs = [
        get_app_dir(),
        os.path.join(get_app_dir(), "bin"),
        get_bundle_dir(),
        os.path.join(get_bundle_dir(), "bin"),
        os.path.join(get_bundle_dir(), "_internal"),
    ]
    for d in search_dirs:
        candidate = os.path.join(d, exe)
        if os.path.isfile(candidate):
            return candidate
    found = shutil.which(name)
    return found


def ensure_bundled_binaries_on_path() -> None:
    """将内置 ffmpeg/ffprobe 所在目录前置加入 PATH。"""
    extra_dirs = [
        get_app_dir(),
        os.path.join(get_app_dir(), "bin"),
        get_bundle_dir(),
        os.path.join(get_bundle_dir(), "bin"),
    ]
    cur_path = os.environ.get("PATH", "")
    parts = [d for d in extra_dirs if os.path.isdir(d)]
    if parts:
        os.environ["PATH"] = os.pathsep.join(parts) + os.pathsep + cur_path


def get_insightface_root() -> str:
    """返回 InsightFace root 目录。

    优先复用用户模型目录下的 ``insightface``（适合离线导入/便携目录），
    若经典路径 ``~/.insightface/models/buffalo_l`` 已完整存在则兼容复用。
    """
    local_root = os.path.join(get_models_dir(), "insightface")
    local_buffalo = os.path.join(local_root, "models", "buffalo_l")
    legacy_root = os.path.join(os.path.expanduser("~"), ".insightface")
    legacy_buffalo = os.path.join(legacy_root, "models", "buffalo_l")

    if os.path.isdir(local_buffalo) and os.listdir(local_buffalo):
        return local_root
    if os.path.isdir(legacy_buffalo) and os.listdir(legacy_buffalo):
        return legacy_root
    os.makedirs(os.path.join(local_root, "models"), exist_ok=True)
    return local_root


# 保持向后兼容的模块级常量
ROOT_DIR = get_bundle_dir()
MODELS_DIR = get_models_dir()
