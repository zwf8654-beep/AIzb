# -*- coding: utf-8 -*-
"""生成「AI直播」(AIzb) 统一品牌图标与启动画面资源。

生成文件：
- assets/icons/aizb.png   (1024x1024 主图标)
- assets/icons/aizb.ico   (Windows 多尺寸 ICO: 16..256)
- assets/icons/aizb.icns  (macOS 多尺寸 ICNS)
- assets/splash.png       (启动画面横幅 640x360)
"""
from __future__ import annotations

import io
import math
import os
import struct
from pathlib import Path
from typing import List, Tuple

from PIL import Image, ImageDraw, ImageFont


ROOT_DIR = Path(__file__).resolve().parent.parent
ICONS_DIR = ROOT_DIR / "assets" / "icons"
SPLASH_PATH = ROOT_DIR / "assets" / "splash.png"


def _find_cjk_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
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
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def render_app_icon(size: int = 1024) -> Image.Image:
    """绘制高对比度、现代直播风格圆角方块图标（AI + 镜头光圈）。"""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    margin = round(size * 0.05)
    radius = round(size * 0.22)

    # 渐变背景（深海蓝到科技靛紫）
    bg = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    bg_draw = ImageDraw.Draw(bg)
    for y in range(margin, size - margin):
        t = (y - margin) / max(1, (size - 2 * margin))
        r = int(18 + 38 * t)
        g = int(42 + 64 * (1 - t * 0.4))
        b = int(118 + 115 * t)
        bg_draw.line([(margin, y), (size - margin, y)], fill=(r, g, b, 255))

    mask = Image.new("L", (size, size), 0)
    mask_draw = ImageDraw.Draw(mask)
    mask_draw.rounded_rectangle(
        [margin, margin, size - margin, size - margin],
        radius=radius,
        fill=255,
    )
    img = Image.composite(bg, img, mask)
    draw = ImageDraw.Draw(img)

    # 外圈高光描边
    draw.rounded_rectangle(
        [margin, margin, size - margin, size - margin],
        radius=radius,
        outline=(135, 195, 255, 140),
        width=max(2, round(size * 0.015)),
    )

    cx, cy = size // 2, int(size * 0.46)
    ring_r = int(size * 0.27)

    # 外发光光环
    for offset, alpha in [(int(size * 0.025), 55), (int(size * 0.012), 110)]:
        draw.ellipse(
            [cx - ring_r - offset, cy - ring_r - offset, cx + ring_r + offset, cy + ring_r + offset],
            outline=(90, 210, 255, alpha),
            width=max(2, round(size * 0.02)),
        )

    # 摄像头主镜头圈
    draw.ellipse(
        [cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r],
        fill=(14, 24, 52, 230),
        outline=(110, 220, 255, 255),
        width=max(3, round(size * 0.032)),
    )

    # 内光圈 & AI 节点连线
    inner_r = int(ring_r * 0.62)
    draw.ellipse(
        [cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r],
        fill=(26, 48, 96, 220),
        outline=(155, 175, 255, 190),
        width=max(2, round(size * 0.014)),
    )

    # 中心 AI 人脸星芒点阵
    pts: List[Tuple[float, float]] = []
    for deg in (210, 330, 90):
        rad = math.radians(deg)
        pts.append((cx + math.cos(rad) * inner_r * 0.56, cy + math.sin(rad) * inner_r * 0.56))
    for i in range(len(pts)):
        p1 = pts[i]
        p2 = pts[(i + 1) % len(pts)]
        draw.line([p1, p2], fill=(120, 235, 255, 210), width=max(2, round(size * 0.018)))
    for px, py in pts:
        nr = max(3, int(size * 0.034))
        draw.ellipse([px - nr, py - nr, px + nr, py + nr], fill=(255, 255, 255, 245))

    # 右上角直播红点徽标 (LIVE)
    dot_r = max(4, int(size * 0.068))
    dx, dy = int(size * 0.77), int(size * 0.23)
    draw.ellipse(
        [dx - dot_r - 3, dy - dot_r - 3, dx + dot_r + 3, dy + dot_r + 3],
        fill=(20, 32, 66, 230),
    )
    draw.ellipse([dx - dot_r, dy - dot_r, dx + dot_r, dy + dot_r], fill=(255, 76, 96, 255))

    # 底部「AI 直播」胶囊标识
    pill_w, pill_h = int(size * 0.56), int(size * 0.16)
    px0 = (size - pill_w) // 2
    py0 = int(size * 0.74)
    draw.rounded_rectangle(
        [px0, py0, px0 + pill_w, py0 + pill_h],
        radius=pill_h // 2,
        fill=(15, 23, 46, 235),
        outline=(120, 210, 255, 220),
        width=max(2, round(size * 0.012)),
    )
    font = _find_cjk_font(max(12, int(pill_h * 0.58)))
    label = "AI直播"
    bbox = draw.textbbox((0, 0), label, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = px0 + (pill_w - tw) / 2 - bbox[0]
    ty = py0 + (pill_h - th) / 2 - bbox[1]
    draw.text((tx, ty), label, font=font, fill=(245, 250, 255, 255))
    return img


def write_icns(icon_1024: Image.Image, out_path: Path) -> None:
    """将多尺寸 PNG 封装为标准 macOS .icns 文件（跨平台纯 Python 生成）。"""
    # macOS ICNS icon types mapped to square pixel sizes
    entries = [
        (b"icp4", 16),
        (b"icp5", 32),
        (b"icp6", 64),
        (b"ic07", 128),
        (b"ic08", 256),
        (b"ic09", 512),
        (b"ic10", 1024),
    ]
    chunks = bytearray()
    for tag, px in entries:
        resized = icon_1024.resize((px, px), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        resized.save(buf, format="PNG")
        png_bytes = buf.getvalue()
        chunks.extend(tag)
        chunks.extend(struct.pack(">I", 8 + len(png_bytes)))
        chunks.extend(png_bytes)

    total_len = 8 + len(chunks)
    with open(out_path, "wb") as f:
        f.write(b"icns")
        f.write(struct.pack(">I", total_len))
        f.write(chunks)


def render_splash(icon_1024: Image.Image, width: int = 680, height: int = 360) -> Image.Image:
    """生成启动画面背景图。"""
    img = Image.new("RGBA", (width, height), (20, 24, 40, 255))
    draw = ImageDraw.Draw(img)

    for y in range(height):
        t = y / max(1, height - 1)
        r = int(18 + 14 * t)
        g = int(24 + 18 * t)
        b = int(42 + 30 * t)
        draw.line([(0, y), (width, y)], fill=(r, g, b, 255))

    draw.rounded_rectangle(
        [1, 1, width - 2, height - 2],
        radius=14,
        outline=(86, 134, 235, 170),
        width=2,
    )

    logo = icon_1024.resize((124, 124), Image.Resampling.LANCZOS)
    img.paste(logo, (42, 102), logo)

    title_font = _find_cjk_font(42)
    sub_font = _find_cjk_font(18)
    tag_font = _find_cjk_font(14)

    draw.text((192, 102), "AI直播", font=title_font, fill=(244, 248, 255, 255))
    draw.text((194, 162), "商业级本地 AI 实时人像处理桌面软件", font=sub_font, fill=(166, 196, 255, 255))
    draw.text((194, 198), "支持 CUDA / DirectML / CoreML 硬件加速  •  隐私全本地推理", font=tag_font, fill=(176, 186, 212, 230))
    return img


def main() -> None:
    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    icon_1024 = render_app_icon(1024)

    png_path = ICONS_DIR / "aizb.png"
    icon_1024.save(png_path, format="PNG")

    ico_path = ICONS_DIR / "aizb.ico"
    ico_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    icon_1024.save(ico_path, format="ICO", sizes=ico_sizes)

    icns_path = ICONS_DIR / "aizb.icns"
    write_icns(icon_1024, icns_path)

    splash = render_splash(icon_1024)
    splash.save(SPLASH_PATH, format="PNG")

    for p in (png_path, ico_path, icns_path, SPLASH_PATH):
        print(f"Generated {p} ({p.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
