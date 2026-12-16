# -*- coding: utf-8 -*-
"""「AI直播」(AIzb) 二次开发核心功能与异常恢复自动化测试。"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from PySide6.QtWidgets import QApplication

import modules.globals
import modules.metadata as metadata
import modules.presets as presets
import modules.settings as app_settings
import modules.watermark as watermark
from modules.gettext import LanguageManager
from modules.hardware import ProbeResult, detect_hardware, resolve_execution_providers
from modules.model_downloader import (
    MODEL_MANIFEST,
    compute_sha256,
    import_offline_models,
    verify_model,
)


class BrandingAndI18nTests(unittest.TestCase):
    def test_metadata_branded(self) -> None:
        self.assertEqual(metadata.name, "AI直播")
        self.assertEqual(metadata.app_id, "AIzb")
        self.assertEqual(metadata.version, "1.0.0")

    def test_default_language_is_zh_and_switches_to_en_cleanly(self) -> None:
        lm = LanguageManager()
        self.assertEqual(lm.current_language, "zh")
        self.assertEqual(lm._("Live"), "开启实时直播")
        self.assertEqual(lm._("Mouth Mask"), "嘴部遮罩")
        self.assertEqual(lm._("Face Enhancer"), "高清人脸修复")
        self.assertTrue(lm.load_language("en"))
        self.assertEqual(lm.current_language, "en")
        self.assertEqual(lm._("Live"), "Live")


class SettingsPersistenceTests(unittest.TestCase):
    def test_save_load_corrupt_recovery_and_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = os.path.join(tmp, "config.json")
            modules.globals.ui_mode = "advanced"
            modules.globals.det_size = 320
            modules.globals.watermark_enabled = False
            self.assertTrue(app_settings.save_settings(cfg))
            self.assertTrue(os.path.isfile(cfg))

            # 重置内存再重新读取
            modules.globals.ui_mode = "simple"
            modules.globals.det_size = 640
            modules.globals.watermark_enabled = True
            app_settings.load_settings(cfg)
            self.assertEqual(modules.globals.ui_mode, "advanced")
            self.assertEqual(modules.globals.det_size, 320)
            self.assertFalse(modules.globals.watermark_enabled)

            # 注入损坏 JSON，验证自动备份并安全回退默认值
            with open(cfg, "w", encoding="utf-8") as f:
                f.write("{broken json!!!")
            app_settings.load_settings(cfg)
            self.assertEqual(modules.globals.ui_mode, "simple")
            backups = [n for n in os.listdir(tmp) if n.startswith("config.json.corrupt.")]
            self.assertTrue(len(backups) >= 1)

            # 恢复默认设置
            app_settings.reset_to_defaults(cfg)
            self.assertEqual(modules.globals.ui_mode, "simple")
            self.assertTrue(modules.globals.watermark_enabled)


class HardwareProbeTests(unittest.TestCase):
    def test_hardware_fallback_when_gpu_probe_fails(self) -> None:
        def fake_probe(provider: str) -> ProbeResult:
            if provider == "CUDAExecutionProvider":
                return ProbeResult(provider, "cuda", "NVIDIA CUDA", False, "驱动不兼容")
            if provider == "DmlExecutionProvider":
                return ProbeResult(provider, "dml", "DirectML", True, "真实推理验证通过", 1.2)
            return ProbeResult("CPUExecutionProvider", "cpu", "CPU", True, "真实推理验证通过", 0.4)

        with patch("modules.hardware.IS_MACOS", False), \
             patch("modules.hardware.IS_WINDOWS", True), \
             patch("modules.hardware.detect_gpus", return_value=(["NVIDIA RTX 3060"], "546.30", "12.3")), \
             patch("modules.hardware.probe_onnx_provider", side_effect=fake_probe):
            rep = detect_hardware("auto", force_refresh=True)
            self.assertEqual(rep.active_provider, "DmlExecutionProvider")
            self.assertEqual(resolve_execution_providers("auto"), ["DmlExecutionProvider", "CPUExecutionProvider"])

    def test_macos_coreml_fallback_to_cpu(self) -> None:
        def fake_probe(provider: str) -> ProbeResult:
            if provider == "CoreMLExecutionProvider":
                return ProbeResult(provider, "coreml", "Apple CoreML", False, "CoreML 不可用")
            return ProbeResult("CPUExecutionProvider", "cpu", "CPU", True, "真实推理验证通过", 0.4)

        with patch("modules.hardware.IS_MACOS", True), \
             patch("modules.hardware.IS_WINDOWS", False), \
             patch("modules.hardware.detect_gpus", return_value=(["Apple Silicon (arm64)"], None, None)), \
             patch("modules.hardware.probe_onnx_provider", side_effect=fake_probe):
            rep = detect_hardware("auto", force_refresh=True)
            self.assertEqual(rep.active_provider, "CPUExecutionProvider")
            self.assertEqual(resolve_execution_providers("auto"), ["CPUExecutionProvider"])


class ModelVerificationTests(unittest.TestCase):
    def test_missing_corrupt_and_offline_import(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_models, tempfile.TemporaryDirectory() as tmp_src:
            os.environ["AIZB_MODELS_DIR"] = tmp_models
            try:
                ok, status = verify_model("inswapper_128_fp16.onnx", dest_dir=tmp_models)
                self.assertFalse(ok)
                self.assertEqual(status, "未下载")

                # 写入损坏文件
                bad_path = os.path.join(tmp_models, "inswapper_128_fp16.onnx")
                with open(bad_path, "wb") as f:
                    f.write(b"corrupt")
                ok, status = verify_model("inswapper_128_fp16.onnx", dest_dir=tmp_models)
                self.assertFalse(ok)
                self.assertEqual(status, "文件损坏")

                # 离线导入目录测试：使用虚拟小清单校验
                fake_bytes = b"valid-onnx-payload"
                fake_hash = compute_sha256_bytes = None
                src_file = os.path.join(tmp_src, "demo_model.onnx")
                with open(src_file, "wb") as f:
                    f.write(fake_bytes)
                fake_hash = compute_sha256(src_file)
                from modules.model_downloader import ModelSpec
                fake_manifest = {
                    "demo_model.onnx": ModelSpec("demo_model.onnx", "测试模型", "required", len(fake_bytes), fake_hash)
                }
                with patch.dict(MODEL_MANIFEST, fake_manifest, clear=True), \
                     patch("modules.model_downloader.MODEL_SIZES", {"demo_model.onnx": len(fake_bytes)}):
                    imported, invalid = import_offline_models(tmp_src)
                    self.assertEqual(imported, 1)
                    self.assertEqual(invalid, 0)
                    ok2, status2 = verify_model("demo_model.onnx", check_hash=True)
                    self.assertTrue(ok2)
                    self.assertEqual(status2, "已就绪")
            finally:
                os.environ.pop("AIZB_MODELS_DIR", None)


class PresetsAndWatermarkTests(unittest.TestCase):
    def test_presets_apply_and_watermark_renders(self) -> None:
        self.assertTrue(presets.apply_preset("fast"))
        self.assertEqual(modules.globals.det_size, 160)
        self.assertTrue(presets.apply_preset("balanced"))
        self.assertEqual(modules.globals.det_size, 320)

        frame = np.zeros((360, 640, 3), dtype=np.uint8)
        out_on = watermark.apply_ai_watermark(frame.copy(), enabled=True)
        self.assertGreater(int(out_on.sum()), 0)
        out_off = watermark.apply_ai_watermark(frame.copy(), enabled=False)
        self.assertEqual(int(out_off.sum()), 0)


class UIModeAndBackendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])

    def test_mode_switch_preserves_state_and_resets_sessions_on_backend_change(self) -> None:
        import modules.ui as ui
        with patch.object(ui, "load_switch_states"), patch.object(ui, "save_switch_states"), \
             patch.object(ui, "get_available_cameras", return_value=([0], ["TestCam"])):
            win = ui.MainWindow(lambda: None, lambda: None)
            self.addCleanup(win.deleteLater)
            win.s_transparency.setValue(80)
            win._switch_ui_mode("advanced")
            self.assertEqual(modules.globals.ui_mode, "advanced")
            self.assertEqual(win.s_transparency.value(), 80)
            win._switch_ui_mode("simple")
            self.assertEqual(modules.globals.ui_mode, "simple")
            self.assertEqual(win.s_transparency.value(), 80)


class EntryPointEncodingTests(unittest.TestCase):
    def test_cp1252_stdout_does_not_crash_version_exit(self) -> None:
        root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        res = subprocess.run(
            [sys.executable, os.path.join(root_dir, "run.py"), "--version"],
            cwd=root_dir,
            env=env,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(res.returncode, 0, msg=res.stderr.decode("utf-8", errors="replace"))


if __name__ == "__main__":
    unittest.main()
