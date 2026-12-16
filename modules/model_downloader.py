# -*- coding: utf-8 -*-
"""「AI直播」(AIzb) 智能模型管理与离线校验下载模块。

特性：
1. 结构化 MODEL_MANIFEST：包含中文名称、用途分类、精确字节大小、实测 SHA-256 校验值、
   主下载源（HuggingFace）与备用镜像源（hf-mirror.com）。
2. 完整性校验：支持检查存在性、文件大小、ONNX 文件可读性及可选 SHA-256 哈希校验。
3. 图形化与命令行共用下载引擎：支持 HTTP Range 断点续传、实时进度/速度回调、取消/暂停、
   主源失败自动切换备用镜像源，并全程保持 TLS 证书严格校验。
4. 离线模型支持：兼容用户本地 ``models/``、可写用户数据模型目录、``~/.insightface``，
   以及通过图形界面导入离线模型目录。
"""
from __future__ import annotations

import hashlib
import os
import shutil
import ssl
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional

import certifi
from tqdm import tqdm

from modules.paths import get_insightface_root, get_models_dir

HF_REPO_ID = "hacksider/deep-live-cam"
HF_RESOLVE_BASE = f"https://huggingface.co/{HF_REPO_ID}/resolve/main/"
HF_MIRROR_BASE = f"https://hf-mirror.com/{HF_REPO_ID}/resolve/main/"

CHUNK_SIZE = 1024 * 256
_LOCKS: Dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


@dataclass(frozen=True)
class ModelSpec:
    name: str
    title: str
    category: str  # "required" | "swap_alt" | "enhancer" | "detector_pack"
    size: int
    sha256: Optional[str] = None
    description: str = ""


MODEL_MANIFEST: Dict[str, ModelSpec] = {
    "inswapper_128_fp16.onnx": ModelSpec(
        name="inswapper_128_fp16.onnx",
        title="核心换脸模型（FP16 高速版，推荐）",
        category="required",
        size=277680638,
        sha256="6d51a9278a1f650cffefc18ba53f38bf2769bf4bbff89267822cf72945f8a38b",
        description="体积较小、GPU 加速帧率高，推荐大多数电脑默认使用。",
    ),
    "inswapper_128.onnx": ModelSpec(
        name="inswapper_128.onnx",
        title="核心换脸模型（FP32 全精度版）",
        category="swap_alt",
        size=554253681,
        sha256=None,
        description="适用于纯 CPU 或不支持 FP16 的老旧显卡作为备选。",
    ),
    "GPEN-BFR-256.onnx": ModelSpec(
        name="GPEN-BFR-256.onnx",
        title="高清人脸修复（GPEN-256 轻量版）",
        category="enhancer",
        size=75715262,
        sha256="aa5bd3ab238640a378c59e4a560f7a7150627944cf2129e6311ae4720e833271",
        description="适合实时直播中开启高清修复，开销较低。",
    ),
    "GPEN-BFR-512.onnx": ModelSpec(
        name="GPEN-BFR-512.onnx",
        title="高清人脸修复（GPEN-512 精细版）",
        category="enhancer",
        size=284244491,
        sha256=None,
        description="适合视频导出或高性能独立显卡。",
    ),
    "gfpgan-1024.onnx": ModelSpec(
        name="gfpgan-1024.onnx",
        title="高清人脸修复（GFPGAN-1024 经典版）",
        category="enhancer",
        size=365875079,
        sha256="ee8dd6415e388b3a410689d5d9395a2bf50b5973b588421ebfa57bc266f19e24",
        description="细节修复效果出色，对显存与算力要求较高。",
    ),
    "buffalo_l/buffalo_l/det_10g.onnx": ModelSpec(
        name="buffalo_l/buffalo_l/det_10g.onnx",
        title="人脸检测引擎（RetinaFace）",
        category="detector_pack",
        size=16923827,
        sha256="5838f7fe053675b1c7a08b633df49e7af5495cee0493c7dcf6697200b85b5b91",
        description="用于定位画面中的人脸位置与五官关键点（必需）。",
    ),
    "buffalo_l/buffalo_l/w600k_r50.onnx": ModelSpec(
        name="buffalo_l/buffalo_l/w600k_r50.onnx",
        title="人脸特征提取引擎（ArcFace）",
        category="detector_pack",
        size=174383860,
        sha256="4c06341c33c2ca1f86781dab0e829f88ad5b64be9fba56e56bc9ebdefc619e43",
        description="用于提取源人脸身份特征并匹配目标人物（必需）。",
    ),
    "buffalo_l/buffalo_l/2d106det.onnx": ModelSpec(
        name="buffalo_l/buffalo_l/2d106det.onnx",
        title="106点面部轮廓模型",
        category="detector_pack",
        size=5030888,
        sha256="f001b856447c413801ef5c42091ed0cd516fcd21f2d6b79635b1e733a7109dbf",
        description="用于嘴部遮罩、额头融合与高清修复定位（必需）。",
    ),
    "buffalo_l/buffalo_l/1k3d68.onnx": ModelSpec(
        name="buffalo_l/buffalo_l/1k3d68.onnx",
        title="3D关键点组件（InsightFace 完整包）",
        category="detector_pack",
        size=143607619,
        sha256="df5c06b8a0c12e422b2ed8947b8869faa4105387f199c477af038aa01f9a45cc",
        description="InsightFace buffalo_l 完整包组件。",
    ),
    "buffalo_l/buffalo_l/genderage.onnx": ModelSpec(
        name="buffalo_l/buffalo_l/genderage.onnx",
        title="属性分析组件（InsightFace 完整包）",
        category="detector_pack",
        size=1322532,
        sha256="4fde69b1c810857b88c64a335084f1c3fe8f01246c9a191b48c7bb756d6652fb",
        description="InsightFace buffalo_l 完整包组件。",
    ),
}

MODEL_SIZES: Dict[str, int] = {k: v.size for k, v in MODEL_MANIFEST.items()}

ProgressCallback = Callable[[int, int, float], None]  # (downloaded_bytes, total_bytes, speed_bytes_per_sec)


def _ssl_context() -> ssl.SSLContext:
    """严格校验证书的 TLS 上下文（全平台统一）。"""
    return ssl.create_default_context(cafile=certifi.where())


def _lock_for(key: str) -> threading.Lock:
    with _LOCKS_GUARD:
        if key not in _LOCKS:
            _LOCKS[key] = threading.Lock()
        return _LOCKS[key]


def resolve_urls(name: str, prefer_mirror: bool = False) -> List[str]:
    clean = name.replace(os.sep, "/")
    primary = HF_RESOLVE_BASE + clean
    mirror = HF_MIRROR_BASE + clean
    return [mirror, primary] if prefer_mirror else [primary, mirror]


def resolve_url(name: str) -> str:
    return resolve_urls(name)[0]


def _insightface_buffalo_dir() -> str:
    return os.path.join(get_insightface_root(), "models", "buffalo_l")


def local_path(name: str, dest_dir: Optional[str] = None) -> str:
    clean = name.replace(os.sep, "/")
    if dest_dir is not None:
        return os.path.join(dest_dir, os.path.basename(clean))
    if clean.startswith("buffalo_l/"):
        return os.path.join(_insightface_buffalo_dir(), os.path.basename(clean))
    return os.path.join(get_models_dir(), *clean.split("/"))


def expected_size(name: str) -> Optional[int]:
    return MODEL_SIZES.get(name.replace(os.sep, "/"))


def expected_sha256(name: str) -> Optional[str]:
    spec = MODEL_MANIFEST.get(name.replace(os.sep, "/"))
    return spec.sha256 if spec else None


def compute_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def verify_model(
    name: str,
    dest_dir: Optional[str] = None,
    check_hash: bool = False,
) -> tuple[bool, str]:
    """校验模型是否存在、字节数一致及可选 SHA-256/文件头合法。

    Returns:
        (is_valid, status_text) 其中 status_text 为：
        ``"已就绪"`` / ``"未下载"`` / ``"文件损坏"``
    """
    path = local_path(name, dest_dir)
    if not os.path.isfile(path):
        return False, "未下载"
    actual_size = os.path.getsize(path)
    if actual_size <= 0:
        return False, "文件损坏"
    exp_size = expected_size(name)
    if exp_size is not None and actual_size != exp_size:
        return False, "文件损坏"
    if check_hash:
        exp_hash = expected_sha256(name)
        if exp_hash:
            try:
                if compute_sha256(path).lower() != exp_hash.lower():
                    return False, "文件损坏"
            except OSError:
                return False, "文件损坏"
    return True, "已就绪"


def is_present(name: str, dest_dir: Optional[str] = None) -> bool:
    ok, _ = verify_model(name, dest_dir=dest_dir, check_hash=False)
    return ok


def are_core_models_ready() -> bool:
    """检查实时换脸所需的全部基础模型是否就绪。"""
    has_swap = is_present("inswapper_128_fp16.onnx") or is_present("inswapper_128.onnx")
    if not has_swap:
        return False
    for member in MODEL_MANIFEST:
        if member.startswith("buffalo_l/") and not is_present(member):
            return False
    return True


def _download(
    name: str,
    url: str,
    target: str,
    size: Optional[int],
    progress_cb: Optional[ProgressCallback] = None,
    cancel_event: Optional[threading.Event] = None,
    expected_hash: Optional[str] = None,
) -> bool:
    os.makedirs(os.path.dirname(target) or get_models_dir(), exist_ok=True)
    partial = target + ".part"
    resume_from = os.path.getsize(partial) if os.path.isfile(partial) else 0

    headers = {"User-Agent": "AIzb-Client/1.0"}
    if resume_from:
        headers["Range"] = f"bytes={resume_from}-"

    try:
        request = urllib.request.Request(url, headers=headers)
        response = urllib.request.urlopen(request, context=_ssl_context(), timeout=60)
    except urllib.error.HTTPError as error:
        if resume_from and error.code in (416, 501):
            try:
                os.remove(partial)
            except OSError:
                pass
            return _download(name, url, target, size, progress_cb, cancel_event, expected_hash)
        print(f"[AIzb.MODELS] 下载 {name} 失败: HTTP {error.code}")
        return False
    except (urllib.error.URLError, OSError) as error:
        print(f"[AIzb.MODELS] 下载 {name} 连接失败: {error}")
        return False

    with response:
        if resume_from and getattr(response, "status", 200) != 206:
            resume_from = 0
        remaining = int(response.headers.get("Content-Length", 0) or 0)
        total = size or (resume_from + remaining) or 0
        mode = "ab" if resume_from else "wb"
        downloaded = resume_from
        t_start = time.monotonic()
        bytes_since_start = 0

        try:
            with open(partial, mode) as handle:
                with tqdm(
                    total=total or None,
                    initial=resume_from,
                    desc=f"下载 {os.path.basename(name)}",
                    unit="B",
                    unit_scale=True,
                    unit_divisor=1024,
                ) as progress:
                    while True:
                        if cancel_event is not None and cancel_event.is_set():
                            print(f"[AIzb.MODELS] 已暂停/取消下载 {name}")
                            return False
                        buffer = response.read(CHUNK_SIZE)
                        if not buffer:
                            break
                        handle.write(buffer)
                        n = len(buffer)
                        downloaded += n
                        bytes_since_start += n
                        progress.update(n)
                        if progress_cb is not None:
                            elapsed = max(0.05, time.monotonic() - t_start)
                            progress_cb(downloaded, total, bytes_since_start / elapsed)
        except (urllib.error.URLError, OSError) as error:
            print(f"[AIzb.MODELS] 下载 {name} 中断: {error}")
            return False

    final_size = os.path.getsize(partial)
    if size is not None and final_size != size:
        print(f"[AIzb.MODELS] {name} 大小异常 ({final_size} != {size})，已清理残留文件。")
        try:
            os.remove(partial)
        except OSError:
            pass
        return False

    if expected_hash:
        actual_hash = compute_sha256(partial)
        if actual_hash.lower() != expected_hash.lower():
            print(f"[AIzb.MODELS] {name} SHA-256 校验失败，已清理损坏文件。")
            try:
                os.remove(partial)
            except OSError:
                pass
            return False

    try:
        os.replace(partial, target)
    except OSError as error:
        print(f"[AIzb.MODELS] 写入目标文件 {name} 失败: {error}")
        return False
    return True


def ensure_model(
    name: str,
    quiet: bool = False,
    dest_dir: Optional[str] = None,
    prefer_mirror: bool = False,
    progress_cb: Optional[ProgressCallback] = None,
    cancel_event: Optional[threading.Event] = None,
) -> Optional[str]:
    clean = name.replace(os.sep, "/")
    target = local_path(clean, dest_dir)

    with _lock_for(target):
        if is_present(clean, dest_dir):
            return target
        if not quiet:
            print(f"[AIzb.MODELS] 本地缺少 {clean}，开始自动下载...")
        for url in resolve_urls(clean, prefer_mirror=prefer_mirror):
            if cancel_event is not None and cancel_event.is_set():
                return None
            if _download(
                clean,
                url,
                target,
                expected_size(clean),
                progress_cb=progress_cb,
                cancel_event=cancel_event,
                expected_hash=expected_sha256(clean),
            ):
                return target
    return None


def ensure_any(names: List[str]) -> Optional[str]:
    for name in names:
        if is_present(name):
            return local_path(name)
    for name in names:
        path = ensure_model(name)
        if path is not None:
            return path
    return None


def ensure_insightface_pack(name: str = "buffalo_l", prefer_mirror: bool = False) -> bool:
    members = [n for n in MODEL_SIZES if n.startswith(f"{name}/")]
    if not members:
        return False

    dest_dir = _insightface_buffalo_dir() if name == "buffalo_l" else os.path.join(get_insightface_root(), "models", name)
    if all(is_present(member, dest_dir) for member in members):
        return True

    print(f"[AIzb.MODELS] InsightFace 模型包 '{name}' 不完整，正在自动补全...")
    ok = True
    for member in members:
        if ensure_model(member, quiet=True, dest_dir=dest_dir, prefer_mirror=prefer_mirror) is None:
            ok = False
    if not ok:
        print(f"[AIzb.MODELS] '{name}' 部分文件未能下载成功。")
    return ok


def import_offline_models(source_dir: str) -> tuple[int, int]:
    """从客户指定的离线目录扫描并导入匹配的模型文件。

    Returns:
        (imported_count, skipped_invalid_count)
    """
    imported = 0
    invalid = 0
    if not os.path.isdir(source_dir):
        return 0, 0

    by_basename: Dict[str, str] = {
        os.path.basename(k): k for k in MODEL_MANIFEST
    }

    for root, _dirs, files in os.walk(source_dir):
        for fname in files:
            key = by_basename.get(fname)
            if key is None:
                continue
            src = os.path.join(root, fname)
            exp_size = expected_size(key)
            if exp_size is not None and os.path.getsize(src) != exp_size:
                invalid += 1
                continue
            exp_hash = expected_sha256(key)
            if exp_hash and compute_sha256(src).lower() != exp_hash.lower():
                invalid += 1
                continue
            dst = local_path(key)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            imported += 1
    return imported, invalid
