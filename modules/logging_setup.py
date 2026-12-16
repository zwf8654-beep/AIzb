# -*- coding: utf-8 -*-
"""「AI直播」(AIzb) 全局日志与中文异常恢复模块。"""
from __future__ import annotations

import logging
import os
import sys
import threading
import traceback
from logging.handlers import RotatingFileHandler
from typing import Callable, Optional

from modules.paths import get_logs_dir

_CONFIGURED = False
_UI_ERROR_HANDLER: Optional[Callable[[str, str], None]] = None


def get_log_file_path() -> str:
    return os.path.join(get_logs_dir(), "aizb.log")


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """初始化 UTF-8 滚动日志与控制台输出。"""
    global _CONFIGURED
    logger = logging.getLogger("AIzb")
    if _CONFIGURED:
        return logger

    logger.setLevel(level)
    log_path = get_log_file_path()
    os.makedirs(os.path.dirname(log_path), exist_ok=True)

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] [%(threadName)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    try:
        file_handler = RotatingFileHandler(
            log_path,
            maxBytes=5 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)
    except OSError as exc:
        print(f"[AIzb.LOG] 无法创建日志文件 {log_path}: {exc}", flush=True)

    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(fmt)
    logger.addHandler(stream_handler)

    _CONFIGURED = True
    logger.info("AI直播日志系统已初始化: %s", log_path)
    return logger


def set_ui_error_handler(handler: Optional[Callable[[str, str], None]]) -> None:
    """注册 GUI 异常弹窗回调: handler(title, friendly_message)。"""
    global _UI_ERROR_HANDLER
    _UI_ERROR_HANDLER = handler


def format_friendly_error(exc: BaseException) -> str:
    """将常见技术异常翻译为普通用户可理解的中文提示。"""
    msg = str(exc)
    lower = msg.lower()
    if isinstance(exc, MemoryError) or "out of memory" in lower or "allocate" in lower:
        return (
            "系统内存或显卡显存不足。\n"
            "建议：\n"
            "1. 关闭其他占用显存/内存的程序（如大型游戏或浏览器多标签）；\n"
            "2. 在性能模式中选择「流畅模式」或降低采集分辨率；\n"
            "3. 暂时关闭高清人脸修复功能。"
        )
    if isinstance(exc, PermissionError) or "access is denied" in lower or "permission" in lower:
        return (
            "文件或设备访问权限不足。\n"
            "建议：\n"
            "1. 请勿将导出文件保存到系统受保护目录（如 C 盘根目录或 Program Files）；\n"
            "2. 若摄像头提示无权限，请在系统设置中开启摄像头隐私权限。"
        )
    if "onnx" in lower or "protobuf" in lower or "invalid graph" in lower:
        return (
            "AI 模型文件可能损坏或不完整。\n"
            "请打开「模型管理」点击「校验全部模型」，并重新下载异常的模型文件。"
        )
    if "cuda" in lower or "cudnn" in lower or "cublas" in lower:
        return (
            "NVIDIA GPU 加速初始化异常。\n"
            "请检查显卡驱动是否正常，或在设置中将加速后端切换为「DirectML」或「CPU」模式。"
        )
    if "camera" in lower or "capture" in lower or "dshow" in lower:
        return (
            "摄像头访问失败。\n"
            "请检查摄像头是否已插稳、未被微信/QQ/浏览器/OBS 等软件占用，并开启了系统摄像头权限。"
        )
    return (
        "程序运行过程中遇到意外异常，已自动记录详细诊断日志。\n"
        f"摘要信息：{msg[:160] if msg else type(exc).__name__}"
    )


def install_global_exception_hooks() -> None:
    """捕获未处理主线程与子线程异常，写入日志并友好提示用户。"""
    logger = setup_logging()

    def _handle(exc_type, exc_value, exc_tb, source: str = "main"):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        tb_text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        logger.error("未捕获异常 (%s):\n%s", source, tb_text)
        if _UI_ERROR_HANDLER is not None:
            try:
                _UI_ERROR_HANDLER("运行异常提示", format_friendly_error(exc_value))
            except Exception:
                pass

    sys.excepthook = lambda et, ev, tb: _handle(et, ev, tb, "main")

    def _thread_hook(args: threading.ExceptHookArgs) -> None:
        _handle(args.exc_type, args.exc_value, args.exc_traceback, f"thread:{args.thread.name if args.thread else 'unknown'}")

    threading.excepthook = _thread_hook
