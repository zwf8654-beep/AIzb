# -*- coding: utf-8 -*-
"""「AI直播」(AIzb) 低开销中文 AI 合成内容标识水印渲染模块。

使用 Pillow 启动期一次性预渲染缓存 BGRA 角标贴图，每帧仅对目标角标 ROI 做向量化
Alpha 混合（< 0.2 ms），避免 cv2.putText 不支持中文及实时绘制字体造成的性能卡顿。
"""
from __future__ import annotations

import os
from typing import Dict, Tuple

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import modules.globals

DEFAULT_WATERMARK_TEXT = "AI 合成画面"
_BADGE_CACHE: Dict[Tuple[str, int], Tuple[np.ndarray, np.ndarray]] = {}


def _find_font(font_size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    ]
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size=font_size)
            except OSError:
                continue
    return ImageFont.load_default()


def _get_badge_textures(text: str, font_size: int) -> Tuple[np.ndarray, np.ndarray]:
    """返回预渲染并缓存的 (bgr_u8, alpha_f32_3ch) 贴图。"""
    key = (text, font_size)
    cached = _BADGE_CACHE.get(key)
    if cached is not None:
        return cached

    font = _find_font(font_size)
    dummy = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    draw = ImageDraw.Draw(dummy)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = max(1, bbox[2] - bbox[0]), max(1, bbox[3] - bbox[1])

    pad_x = max(8, font_size // 2)
    pad_y = max(4, font_size // 3)
    w = tw + pad_x * 2
    h = th + pad_y * 2

    badge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(badge)
    bdraw.rounded_rectangle(
        [0, 0, w - 1, h - 1],
        radius=max(4, h // 3),
        fill=(14, 18, 30, 165),
        outline=(120, 190, 255, 160),
        width=1,
    )
    tx = pad_x - bbox[0]
    ty = pad_y - bbox[1]
    bdraw.text((tx, ty), text, font=font, fill=(242, 248, 255, 240))

    rgba = np.array(badge, dtype=np.uint8)
    bgr = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2BGR)
    alpha = (rgba[:, :, 3:4].astype(np.float32)) / 255.0
    _BADGE_CACHE[key] = (bgr, alpha)
    return bgr, alpha


def apply_ai_watermark(
    frame: np.ndarray,
    text: str = DEFAULT_WATERMARK_TEXT,
    enabled: bool | None = None,
) -> np.ndarray:
    """在右下角叠加清晰透明的中文「AI 合成画面」标识。"""
    if frame is None or frame.ndim != 3 or frame.shape[2] != 3:
        return frame
    is_on = getattr(modules.globals, "watermark_enabled", True) if enabled is None else enabled
    if not is_on:
        return frame

    fh, fw = frame.shape[:2]
    if fw < 140 or fh < 80:
        return frame

    font_size = max(12, min(22, int(round(fh / 34.0))))
    bgr_badge, alpha = _get_badge_textures(text, font_size)
    bh, bw = bgr_badge.shape[:2]

    margin_x = max(10, int(fw * 0.015))
    margin_y = max(10, int(fh * 0.015))
    x1 = fw - margin_x
    y1 = fh - margin_y
    x0 = x1 - bw
    y0 = y1 - bh
    if x0 < 0 or y0 < 0:
        return frame

    roi = frame[y0:y1, x0:x1]
    blended = roi.astype(np.float32) * (1.0 - alpha) + bgr_badge.astype(np.float32) * alpha
    frame[y0:y1, x0:x1] = np.clip(blended, 0, 255).astype(np.uint8)
    return frame
