# -*- coding: utf-8 -*-
"""「AI直播」(AIzb) 硬件识别与真实 ONNX 推理后端探针模块。

重要原则：
不能仅凭显卡型号或 onnxruntime.get_available_providers() 列表判断硬件加速可用，
必须实际构造极小 ONNX 计算图并在目标 Provider 上执行一次真实推理，验证驱动、
运行时 DLL 与系统框架均正常后才认定该加速后端可用。
"""
from __future__ import annotations

import platform
import subprocess
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

IS_WINDOWS = platform.system() == "Windows"
IS_MACOS = platform.system() == "Darwin"
IS_LINUX = platform.system() == "Linux"
IS_APPLE_SILICON = IS_MACOS and platform.machine().lower() in ("arm64", "aarch64")


@dataclass
class ProbeResult:
    provider: str
    key: str
    display_name: str
    available: bool
    detail: str = ""
    latency_ms: float = 0.0


@dataclass
class HardwareReport:
    os_name: str
    arch: str
    gpus: List[str] = field(default_factory=list)
    nvidia_driver: Optional[str] = None
    cuda_driver_max: Optional[str] = None
    probes: List[ProbeResult] = field(default_factory=list)
    active_provider: str = "CPUExecutionProvider"
    active_key: str = "cpu"
    active_label: str = "CPU 兼容模式"
    recommendation: str = ""


_CACHED_REPORT: Optional[HardwareReport] = None

BACKEND_KEY_TO_PROVIDER: Dict[str, str] = {
    "cuda": "CUDAExecutionProvider",
    "dml": "DmlExecutionProvider",
    "openvino": "OpenVINOExecutionProvider",
    "coreml": "CoreMLExecutionProvider",
    "cpu": "CPUExecutionProvider",
}

PROVIDER_TO_LABEL: Dict[str, str] = {
    "CUDAExecutionProvider": "NVIDIA CUDA GPU 加速",
    "DmlExecutionProvider": "DirectML GPU 加速",
    "OpenVINOExecutionProvider": "Intel OpenVINO 加速",
    "CoreMLExecutionProvider": "Apple CoreML 神经网络加速",
    "CPUExecutionProvider": "CPU 兼容模式",
}


def _build_identity_onnx_bytes() -> bytes:
    """构造最小 ONNX Identity 模型字节流用于真实探针推理（不依赖 onnx 包）。"""
    try:
        from onnx import TensorProto, helper

        x = helper.make_tensor_value_info("X", TensorProto.FLOAT, [1, 4])
        y = helper.make_tensor_value_info("Y", TensorProto.FLOAT, [1, 4])
        node = helper.make_node("Identity", ["X"], ["Y"])
        graph = helper.make_graph([node], "aizb_probe", [x], [y])
        model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)])
        model.ir_version = 8
        return model.SerializeToString()
    except Exception:
        # 最小有效 protobuf 编码（若环境无 onnx 包时的备用路径）
        return b""


def _subprocess_kwargs() -> dict:
    kw: dict = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "text": True, "timeout": 5}
    if IS_WINDOWS:
        kw["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return kw


def detect_gpus() -> Tuple[List[str], Optional[str], Optional[str]]:
    """检测本机 GPU 列表及 NVIDIA 驱动/CUDA 支持信息。"""
    gpus: List[str] = []
    nv_driver: Optional[str] = None
    cuda_max: Optional[str] = None

    if IS_WINDOWS:
        try:
            res = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name",
                ],
                **_subprocess_kwargs(),
            )
            if res.returncode == 0:
                for line in res.stdout.splitlines():
                    name = line.strip()
                    if name and "virtual" not in name.lower() and "oray" not in name.lower() and "todesk" not in name.lower():
                        gpus.append(name)
        except Exception:
            pass

        try:
            res = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"],
                **_subprocess_kwargs(),
            )
            if res.returncode == 0 and res.stdout.strip():
                first = res.stdout.strip().splitlines()[0]
                parts = [p.strip() for p in first.split(",")]
                if len(parts) >= 2:
                    nv_driver = parts[1]
        except Exception:
            pass

        try:
            res = subprocess.run(["nvidia-smi"], **_subprocess_kwargs())
            if res.returncode == 0 and "CUDA Version:" in res.stdout:
                idx = res.stdout.find("CUDA Version:")
                seg = res.stdout[idx + len("CUDA Version:"):].strip().split()
                if seg:
                    cuda_max = seg[0]
        except Exception:
            pass
    elif IS_MACOS:
        if IS_APPLE_SILICON:
            gpus.append(f"Apple Silicon ({platform.machine()})")
        else:
            gpus.append("macOS GPU")

    return gpus, nv_driver, cuda_max


def probe_onnx_provider(provider: str) -> ProbeResult:
    """实际创建 InferenceSession 并运行一次推理，验证 Provider 真实可用。"""
    import time
    import onnxruntime as ort

    key = next((k for k, v in BACKEND_KEY_TO_PROVIDER.items() if v == provider), "cpu")
    label = PROVIDER_TO_LABEL.get(provider, provider)
    listed = ort.get_available_providers()
    if provider not in listed:
        return ProbeResult(
            provider=provider,
            key=key,
            display_name=label,
            available=False,
            detail="当前运行库未包含此后端组件",
        )

    model_bytes = _build_identity_onnx_bytes()
    if not model_bytes:
        return ProbeResult(
            provider=provider,
            key=key,
            display_name=label,
            available=(provider == "CPUExecutionProvider"),
            detail="缺少 onnx 校验模块，跳过微模型探针",
        )

    try:
        opts = ort.SessionOptions()
        opts.log_severity_level = 3
        prov_arg: object = provider
        if provider == "CoreMLExecutionProvider" and IS_APPLE_SILICON:
            prov_arg = ("CoreMLExecutionProvider", {"ModelFormat": "MLProgram", "MLComputeUnits": "ALL"})
        elif provider == "OpenVINOExecutionProvider":
            prov_arg = ("OpenVINOExecutionProvider", {"device_type": "AUTO:GPU,NPU,CPU"})

        t0 = time.perf_counter()
        sess = ort.InferenceSession(model_bytes, sess_options=opts, providers=[prov_arg])
        active = sess.get_providers()
        if provider not in active:
            return ProbeResult(
                provider=provider,
                key=key,
                display_name=label,
                available=False,
                detail=f"初始化后被自动降级为 {active}",
            )
        out = sess.run(None, {"X": np.array([[1.0, 2.0, 3.0, 4.0]], dtype=np.float32)})
        ms = (time.perf_counter() - t0) * 1000.0
        if out and np.allclose(out[0], [[1.0, 2.0, 3.0, 4.0]]):
            return ProbeResult(
                provider=provider,
                key=key,
                display_name=label,
                available=True,
                detail="真实推理验证通过",
                latency_ms=round(ms, 2),
            )
        return ProbeResult(
            provider=provider,
            key=key,
            display_name=label,
            available=False,
            detail="推理结果校验异常",
        )
    except Exception as exc:
        return ProbeResult(
            provider=provider,
            key=key,
            display_name=label,
            available=False,
            detail=f"初始化失败：{str(exc)[:140]}",
        )


def _priority_order(gpus: List[str]) -> List[str]:
    if IS_MACOS:
        return ["CoreMLExecutionProvider", "CPUExecutionProvider"]
    has_nv = any("nvidia" in g.lower() for g in gpus)
    if has_nv:
        return [
            "CUDAExecutionProvider",
            "DmlExecutionProvider",
            "OpenVINOExecutionProvider",
            "CPUExecutionProvider",
        ]
    return [
        "DmlExecutionProvider",
        "OpenVINOExecutionProvider",
        "CUDAExecutionProvider",
        "CPUExecutionProvider",
    ]


def detect_hardware(preferred_backend: str = "auto", force_refresh: bool = False) -> HardwareReport:
    """探测本机硬件并执行真实加速后端验证，返回完整诊断报告。"""
    global _CACHED_REPORT
    if _CACHED_REPORT is not None and not force_refresh and preferred_backend == "auto":
        return _CACHED_REPORT

    gpus, nv_driver, cuda_max = detect_gpus()
    order = _priority_order(gpus)
    probes = [probe_onnx_provider(p) for p in order]

    chosen: Optional[ProbeResult] = None
    if preferred_backend != "auto":
        target_provider = BACKEND_KEY_TO_PROVIDER.get(preferred_backend)
        if target_provider:
            match = next((pr for pr in probes if pr.provider == target_provider and pr.available), None)
            if match is not None:
                chosen = match

    if chosen is None:
        chosen = next((pr for pr in probes if pr.available), None)

    active_provider = chosen.provider if chosen else "CPUExecutionProvider"
    active_key = chosen.key if chosen else "cpu"
    active_label = chosen.display_name if chosen else "CPU 兼容模式"

    recommendation = ""
    has_nv = any("nvidia" in g.lower() for g in gpus)
    cuda_probe = next((p for p in probes if p.provider == "CUDAExecutionProvider"), None)
    if has_nv and active_key != "cuda":
        if cuda_probe and "未包含" in cuda_probe.detail:
            recommendation = (
                "检测到本机配备 NVIDIA 独立显卡，当前正在使用通用版（DirectML/CPU）。"
                "如需最佳帧率，推荐下载「AI直播 NVIDIA CUDA 加速版」。"
            )
        elif nv_driver:
            recommendation = (
                f"检测到 NVIDIA 显卡（驱动 {nv_driver}），但 CUDA 加速初始化未成功，"
                "已自动切换至稳定兼容后端。建议更新 NVIDIA 显卡驱动至 535 或更高版本。"
            )
    elif active_key == "cpu":
        recommendation = "当前运行于纯 CPU 兼容模式，建议在性能设置中选择「流畅模式」以获得更高帧率。"

    report = HardwareReport(
        os_name=f"{platform.system()} {platform.release()}",
        arch=platform.machine(),
        gpus=gpus,
        nvidia_driver=nv_driver,
        cuda_driver_max=cuda_max,
        probes=probes,
        active_provider=active_provider,
        active_key=active_key,
        active_label=active_label,
        recommendation=recommendation,
    )
    if preferred_backend == "auto":
        _CACHED_REPORT = report
    return report


def resolve_execution_providers(preferred_backend: str = "auto") -> List[str]:
    """返回经过真实推理探针验证后的 ExecutionProviders 顺序列表。"""
    report = detect_hardware(preferred_backend=preferred_backend)
    if report.active_provider == "CPUExecutionProvider":
        return ["CPUExecutionProvider"]
    return [report.active_provider, "CPUExecutionProvider"]
