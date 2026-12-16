# -*- coding: utf-8 -*-
"""「AI直播」(AIzb) 性能模式预设模块（流畅 / 均衡 / 高清 / 自定义）。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

import modules.globals
from modules.settings import set_pref


@dataclass(frozen=True)
class PerformancePreset:
    key: str
    label: str
    description: str
    capture_resolution: tuple[int, int]
    det_size: int
    enhancer: str  # "None" | "GPEN-256" | "GFPGAN" | "GPEN-512"
    poisson_blend: bool
    live_async_swap: bool


PRESETS: Dict[str, PerformancePreset] = {
    "fast": PerformancePreset(
        key="fast",
        label="流畅模式",
        description="优先降低延迟与资源占用（640×480、检测 160、关闭高清修复）",
        capture_resolution=(640, 480),
        det_size=160,
        enhancer="None",
        poisson_blend=False,
        live_async_swap=True,
    ),
    "balanced": PerformancePreset(
        key="balanced",
        label="均衡模式",
        description="平衡实时帧率与画面自然度（640×480、检测 320、异步平滑）",
        capture_resolution=(640, 480),
        det_size=320,
        enhancer="None",
        poisson_blend=False,
        live_async_swap=True,
    ),
    "quality": PerformancePreset(
        key="quality",
        label="高清模式",
        description="优先画面细节与高清修复（960×540、检测 640、开启 GPEN-256）",
        capture_resolution=(960, 540),
        det_size=640,
        enhancer="GPEN-256",
        poisson_blend=False,
        live_async_swap=False,
    ),
}


def apply_preset(preset_key: str) -> bool:
    """将指定预设参数应用到全局运行时状态；custom 不改动具体参数。"""
    if preset_key == "custom":
        modules.globals.performance_preset = "custom"
        set_pref("performance_preset", "custom")
        return True

    preset = PRESETS.get(preset_key)
    if preset is None:
        return False

    modules.globals.performance_preset = preset.key
    modules.globals.capture_resolution = preset.capture_resolution
    modules.globals.det_size = preset.det_size
    modules.globals.poisson_blend = preset.poisson_blend
    modules.globals.live_async_swap = preset.live_async_swap

    modules.globals.fp_ui["face_enhancer"] = preset.enhancer == "GFPGAN"
    modules.globals.fp_ui["face_enhancer_gpen256"] = preset.enhancer == "GPEN-256"
    modules.globals.fp_ui["face_enhancer_gpen512"] = preset.enhancer == "GPEN-512"

    set_pref("performance_preset", preset.key)
    set_pref("capture_resolution", list(preset.capture_resolution))
    set_pref("det_size", preset.det_size)
    return True


def detect_matching_preset() -> str:
    """检查当前 globals 参数是否匹配某个内置预设，不匹配则返回 custom。"""
    cur_enhancer = "None"
    if modules.globals.fp_ui.get("face_enhancer"):
        cur_enhancer = "GFPGAN"
    elif modules.globals.fp_ui.get("face_enhancer_gpen256"):
        cur_enhancer = "GPEN-256"
    elif modules.globals.fp_ui.get("face_enhancer_gpen512"):
        cur_enhancer = "GPEN-512"

    for key, p in PRESETS.items():
        if (
            tuple(modules.globals.capture_resolution) == p.capture_resolution
            and int(modules.globals.det_size) == p.det_size
            and cur_enhancer == p.enhancer
            and bool(modules.globals.poisson_blend) == p.poisson_blend
            and bool(modules.globals.live_async_swap) == p.live_async_swap
        ):
            return key
    return "custom"
