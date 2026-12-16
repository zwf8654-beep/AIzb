# -*- coding: utf-8 -*-
"""集中式平台与硬件加速检测（结合真实 ONNX 推理探针）。"""
from __future__ import annotations

import platform as _platform
import sys
from typing import List, Tuple

from modules.hardware import detect_hardware

IS_WINDOWS: bool = _platform.system() == "Windows"
IS_MACOS: bool = _platform.system() == "Darwin"
IS_LINUX: bool = _platform.system() == "Linux"
IS_APPLE_SILICON: bool = IS_MACOS and _platform.machine().lower() in ("arm64", "aarch64")


def _detect_torch_cuda() -> bool:
    try:
        import torch  # noqa: WPS433
        return bool(torch.cuda.is_available())
    except Exception:
        return False


def _detect_onnx_providers() -> List[str]:
    try:
        import onnxruntime
        return list(onnxruntime.get_available_providers())
    except Exception:
        return []


HAS_TORCH_CUDA: bool = _detect_torch_cuda()
ONNX_PROVIDERS: List[str] = _detect_onnx_providers()
HAS_CUDA_PROVIDER: bool = "CUDAExecutionProvider" in ONNX_PROVIDERS
HAS_COREML_PROVIDER: bool = "CoreMLExecutionProvider" in ONNX_PROVIDERS
HAS_DML_PROVIDER: bool = "DmlExecutionProvider" in ONNX_PROVIDERS
HAS_OPENVINO_PROVIDER: bool = "OpenVINOExecutionProvider" in ONNX_PROVIDERS

OPENVINO_PROVIDER_CONFIG = (
    "OpenVINOExecutionProvider",
    {"device_type": "AUTO:GPU,NPU,CPU"},
)


def camera_backends() -> List[Tuple[int, int]]:
    """Return an ordered list of ``(device_index, cv2_backend)`` attempts."""
    import cv2

    if IS_WINDOWS:
        return [
            (0, cv2.CAP_MSMF),
            (0, cv2.CAP_DSHOW),
            (0, cv2.CAP_ANY),
        ]
    return [(0, cv2.CAP_ANY)]


def accelerator_label() -> str:
    report = detect_hardware()
    return report.active_label


def print_banner() -> None:
    """Print a one-line summary of the platform + accelerator selection."""
    os_label = f"{_platform.system()} {_platform.machine()}"
    report = detect_hardware()
    print(
        f"[AIzb.platform] {os_label} | python {sys.version.split()[0]} | "
        f"active: {report.active_label} ({report.active_provider}) | providers: {ONNX_PROVIDERS}",
        flush=True,
    )
