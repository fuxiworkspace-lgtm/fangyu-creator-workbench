#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""房语AI 自定义模型配置：以私有权限原子保存本机 API 配置。

配置只写本机 ~/.fangyuai/config.json，不进日志、不进工作台业务数据、不上传。
字段与网页端「模型配置」完全一致（OpenAI 兼容）。
"""
from __future__ import annotations

import json
import os
import stat
import tempfile
from pathlib import Path
from typing import Any

STATE_DIR = Path.home() / ".fangyuai"
CONFIG_FILE = STATE_DIR / "config.json"

DEFAULT: dict[str, Any] = {
    "textBase": "https://api.deepseek.com/v1",
    "textKey": "",
    "textModel": "deepseek-chat",
    "imageBase": "https://api.openai.com/v1",
    "imageKey": "",
    "imageModel": "gpt-image-1",
    "videoBase": "https://api.openai.com/v1",
    "videoKey": "",
    "videoModel": "gpt-4o",
    "visionModel": "gpt-4o",
}


def private_directory(path: Path) -> None:
    """创建仅当前用户可访问的目录。"""
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass


def restrict_file(path: Path) -> None:
    """把文件权限收紧到仅当前用户可读写（Windows 上尽力而为）。"""
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def atomic_json(path: Path, payload: Any) -> None:
    """原子写入 JSON，避免半截文件。"""
    private_directory(path.parent)
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp-", dir=str(path.parent))
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        restrict_file(tmp)
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def load_config() -> dict[str, Any]:
    cfg = dict(DEFAULT)
    try:
        if CONFIG_FILE.is_file():
            with CONFIG_FILE.open("r", encoding="utf-8") as handle:
                saved = json.load(handle)
            if isinstance(saved, dict):
                for key in DEFAULT:
                    if saved.get(key) not in (None, ""):
                        cfg[key] = saved[key]
    except Exception:
        pass
    return cfg


def save_config(cfg: dict[str, Any]) -> None:
    merged = dict(DEFAULT)
    for key in DEFAULT:
        if cfg.get(key) not in (None, ""):
            merged[key] = cfg[key]
    atomic_json(CONFIG_FILE, merged)


def mask_key(key: str) -> str:
    key = str(key or "")
    if len(key) <= 8:
        return "••••••••"
    return key[:6] + "••••" + key[-4:]
