# -*- coding: utf-8 -*-
"""「AI直播」(AIzb) 用户配置持久化与恢复模块。"""
from __future__ import annotations

import json
import os
import shutil
import time
from typing import Any, Dict

import modules.globals
from modules.paths import get_config_path, get_user_data_dir

DEFAULT_SETTINGS: Dict[str, Any] = {
    "language": "zh",
    "ui_mode": "simple",
    "performance_preset": "balanced",
    "preferred_backend": "auto",
    "camera_index": 0,
    "camera_name": "",
    "capture_resolution": [640, 480],
    "det_size": 320,
    "watermark_enabled": True,
    "first_run_completed": False,
    "mirror_source": "hf",
    "window_size": None,
    # 上游功能开关与滑块
    "keep_fps": True,
    "keep_audio": True,
    "keep_frames": False,
    "many_faces": False,
    "map_faces": False,
    "poisson_blend": False,
    "color_correction": False,
    "nsfw_filter": False,
    "live_mirror": False,
    "live_resizable": True,
    "fp_ui": {
        "face_enhancer": False,
        "face_enhancer_gpen256": False,
        "face_enhancer_gpen512": False,
    },
    "show_fps": True,
    "live_async_swap": True,
    "opacity": 1.0,
    "sharpness": 0.0,
    "forehead_height": 1.0,
}

_RUNTIME_PREFS: Dict[str, Any] = dict(DEFAULT_SETTINGS)


def get_pref(key: str, default: Any = None) -> Any:
    return _RUNTIME_PREFS.get(key, DEFAULT_SETTINGS.get(key, default))


def set_pref(key: str, value: Any) -> None:
    _RUNTIME_PREFS[key] = value


def _backup_corrupt_file(path: str) -> None:
    try:
        if os.path.isfile(path):
            backup = f"{path}.corrupt.{int(time.time())}"
            shutil.copy2(path, backup)
    except OSError:
        pass


def _maybe_migrate_legacy_switch_states() -> Dict[str, Any] | None:
    """兼容迁移旧版 switch_states.json。"""
    candidates = [
        "switch_states.json",
        os.path.join(get_user_data_dir(), "switch_states.json"),
    ]
    for path in candidates:
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
        except FileNotFoundError:
            continue
        except (OSError, json.JSONDecodeError):
            continue
    return None


def apply_state_to_globals(state: Dict[str, Any]) -> None:
    """将配置字典安全校验后写入 modules.globals 与运行时偏好。"""
    merged = dict(DEFAULT_SETTINGS)
    merged.update({k: v for k, v in state.items() if v is not None})

    # 字符串枚举校验
    if merged.get("ui_mode") not in ("simple", "advanced"):
        merged["ui_mode"] = "simple"
    if merged.get("performance_preset") not in ("fast", "balanced", "quality", "custom"):
        merged["performance_preset"] = "balanced"
    if merged.get("preferred_backend") not in ("auto", "cuda", "dml", "openvino", "coreml", "cpu"):
        merged["preferred_backend"] = "auto"

    modules.globals.lang = str(merged.get("language", "zh") or "zh")
    modules.globals.ui_mode = merged["ui_mode"]
    modules.globals.performance_preset = merged["performance_preset"]
    modules.globals.preferred_backend = merged["preferred_backend"]
    modules.globals.watermark_enabled = bool(merged.get("watermark_enabled", True))

    modules.globals.keep_fps = bool(merged.get("keep_fps", True))
    modules.globals.keep_audio = bool(merged.get("keep_audio", True))
    modules.globals.keep_frames = bool(merged.get("keep_frames", False))
    modules.globals.many_faces = bool(merged.get("many_faces", False))
    modules.globals.map_faces = bool(merged.get("map_faces", False))
    modules.globals.poisson_blend = bool(merged.get("poisson_blend", False))
    modules.globals.color_correction = bool(merged.get("color_correction", False))
    modules.globals.nsfw_filter = bool(merged.get("nsfw_filter", False))
    modules.globals.live_mirror = bool(merged.get("live_mirror", False))
    modules.globals.live_resizable = bool(merged.get("live_resizable", True))
    modules.globals.show_fps = bool(merged.get("show_fps", True))
    modules.globals.live_async_swap = bool(merged.get("live_async_swap", True))

    fp_ui = merged.get("fp_ui")
    if isinstance(fp_ui, dict):
        modules.globals.fp_ui = {
            "face_enhancer": bool(fp_ui.get("face_enhancer", False)),
            "face_enhancer_gpen256": bool(fp_ui.get("face_enhancer_gpen256", False)),
            "face_enhancer_gpen512": bool(fp_ui.get("face_enhancer_gpen512", False)),
        }

    # 每次启动嘴部遮罩默认从 0 开始（与上游回归保护一致）
    modules.globals.mouth_mask_size = 0.0
    modules.globals.mouth_mask = False
    modules.globals.show_mouth_mask_box = False

    opacity = state.get("opacity", DEFAULT_SETTINGS["opacity"])
    modules.globals.opacity = (
        float(opacity) if isinstance(opacity, (int, float)) and not isinstance(opacity, bool) and 0.0 <= opacity <= 1.0 else 1.0
    )

    sharpness = state.get("sharpness", DEFAULT_SETTINGS["sharpness"])
    modules.globals.sharpness = (
        float(sharpness) if isinstance(sharpness, (int, float)) and not isinstance(sharpness, bool) and 0.0 <= sharpness <= 5.0 else 0.0
    )

    forehead = state.get("forehead_height", DEFAULT_SETTINGS["forehead_height"])
    modules.globals.forehead_height = (
        float(forehead) if type(forehead) in (int, float) and 0 <= forehead <= 1 else 1.0
    )

    res = state.get("capture_resolution", DEFAULT_SETTINGS["capture_resolution"])
    if isinstance(res, (list, tuple)) and len(res) == 2:
        try:
            w, h = int(res[0]), int(res[1])
            if 160 <= w <= 7680 and 120 <= h <= 4320:
                modules.globals.capture_resolution = (w, h)
                merged["capture_resolution"] = [w, h]
        except (TypeError, ValueError):
            pass

    det_size = state.get("det_size", DEFAULT_SETTINGS["det_size"])
    if det_size in (160, 320, 640):
        modules.globals.det_size = int(det_size)
        merged["det_size"] = int(det_size)
    else:
        modules.globals.det_size = DEFAULT_SETTINGS["det_size"]
        merged["det_size"] = DEFAULT_SETTINGS["det_size"]

    _RUNTIME_PREFS.clear()
    _RUNTIME_PREFS.update(merged)


def collect_state_from_globals() -> Dict[str, Any]:
    state = dict(_RUNTIME_PREFS)
    state.update(
        {
            "language": getattr(modules.globals, "lang", "zh"),
            "ui_mode": getattr(modules.globals, "ui_mode", "simple"),
            "performance_preset": getattr(modules.globals, "performance_preset", "balanced"),
            "preferred_backend": getattr(modules.globals, "preferred_backend", "auto"),
            "watermark_enabled": bool(getattr(modules.globals, "watermark_enabled", True)),
            "keep_fps": bool(modules.globals.keep_fps),
            "keep_audio": bool(modules.globals.keep_audio),
            "keep_frames": bool(modules.globals.keep_frames),
            "many_faces": bool(modules.globals.many_faces),
            "map_faces": bool(modules.globals.map_faces),
            "poisson_blend": bool(modules.globals.poisson_blend),
            "color_correction": bool(modules.globals.color_correction),
            "nsfw_filter": bool(modules.globals.nsfw_filter),
            "live_mirror": bool(modules.globals.live_mirror),
            "live_resizable": bool(modules.globals.live_resizable),
            "fp_ui": dict(modules.globals.fp_ui),
            "show_fps": bool(modules.globals.show_fps),
            "live_async_swap": bool(modules.globals.live_async_swap),
            "opacity": float(modules.globals.opacity),
            "sharpness": float(modules.globals.sharpness),
            "forehead_height": float(modules.globals.forehead_height),
            "capture_resolution": list(modules.globals.capture_resolution),
            "det_size": int(modules.globals.det_size),
        }
    )
    return state


def load_settings(config_path: str | None = None) -> Dict[str, Any]:
    """读取用户配置；损坏时自动备份并恢复安全默认值。"""
    path = config_path or get_config_path()
    data: Dict[str, Any] | None = None
    try:
        with open(path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            data = loaded
        else:
            _backup_corrupt_file(path)
    except FileNotFoundError:
        data = _maybe_migrate_legacy_switch_states()
    except (OSError, json.JSONDecodeError):
        _backup_corrupt_file(path)
        data = None

    if data is None:
        data = {}
    apply_state_to_globals(data)
    return dict(_RUNTIME_PREFS)


def save_settings(config_path: str | None = None) -> bool:
    """原子化写入用户配置。"""
    path = config_path or get_config_path()
    state = collect_state_from_globals()
    tmp_path = f"{path}.tmp"
    try:
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, path)
        return True
    except OSError:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except OSError:
            pass
        return False


def reset_to_defaults(config_path: str | None = None) -> Dict[str, Any]:
    """恢复全部配置为默认安全值并立即持久化。"""
    apply_state_to_globals(dict(DEFAULT_SETTINGS))
    save_settings(config_path)
    return dict(_RUNTIME_PREFS)
