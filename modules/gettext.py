# -*- coding: utf-8 -*-
"""「AI直播」(AIzb) 多语言管理模块（默认简体中文）。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

from modules.paths import get_locales_dir

SUPPORTED_LANGUAGES: Dict[str, str] = {
    "zh": "简体中文",
    "en": "English",
    "ko": "한국어",
    "de": "Deutsch",
    "es": "Español",
    "pt-br": "Português (BR)",
    "ru": "Русский",
    "tr": "Türkçe",
    "th": "ไทย",
    "id": "Bahasa Indonesia",
    "fi": "Suomi",
    "km": "ភាសាខ្មែរ",
}


class LanguageManager:
    def __init__(self, default_language: str = "zh"):
        self.current_language = default_language
        self.translations: Dict[str, str] = {}
        if not self.load_language(default_language) and default_language != "zh":
            self.load_language("zh")

    def load_language(self, language_code: str) -> bool:
        """加载指定语言包；切换至英文时清空翻译表以恢复原文键。"""
        code = (language_code or "zh").strip().lower()
        if code in ("zh-cn", "zh_cn", "zh-hans"):
            code = "zh"
        if code == "en":
            self.translations = {}
            self.current_language = "en"
            return True
        file_path = Path(get_locales_dir()) / f"{code}.json"
        if not file_path.is_file():
            # 回退源码目录
            file_path = Path(__file__).parent.parent / f"locales/{code}.json"
        try:
            with open(file_path, "r", encoding="utf-8") as file:
                data = json.load(file)
            if isinstance(data, dict):
                self.translations = {str(k): str(v) for k, v in data.items()}
                self.current_language = code
                return True
        except (OSError, json.JSONDecodeError) as exc:
            print(f"[AIzb.i18n] 无法加载语言包 {code}: {exc}")
        return False

    def _(self, key: str, default: str | None = None) -> str:
        """获取本地化文本。"""
        if not key:
            return ""
        if key in self.translations:
            return self.translations[key]
        return default if default is not None else key
