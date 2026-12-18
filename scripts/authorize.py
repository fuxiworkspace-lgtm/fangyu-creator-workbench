#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""房语AI 模型配置向导：交互式填写三类自定义模型并保存到本机。

网页端「模型配置」与这里共用同一份 ~/.fangyuai/config.json。
既有配置会显示出来，可只改其中几项。
"""
from __future__ import annotations

from cli import ChineseArgumentParser, configure_streams
import sys
from config_store import DEFAULT, CONFIG_FILE, load_config, save_config, mask_key

sys.dont_write_bytecode = True
configure_streams()

LABELS = [
    ("textBase", "文字模型 接口地址 Base URL"),
    ("textKey", "文字模型 API Key"),
    ("textModel", "文字模型名（如 deepseek-chat）"),
    ("imageBase", "图片模型 接口地址 Base URL"),
    ("imageKey", "图片模型 API Key"),
    ("imageModel", "图片模型名（如 gpt-image-1）"),
    ("videoBase", "视频模型 接口地址 Base URL"),
    ("videoKey", "视频模型 API Key"),
    ("videoModel", "视频模型名（如 gpt-4o）"),
    ("visionModel", "视觉理解模型名（读封面/画面）"),
]


def main() -> int:
    parser = ChineseArgumentParser(description="房语AI · 配置自定义 AI 模型（OpenAI 兼容）")
    parser.add_argument("--show", action="store_true", help="只显示当前配置，不修改")
    parser.add_argument("--reset", action="store_true", help="恢复默认值（清空密钥）")
    args = parser.parse_args()

    cfg = load_config()

    if args.show:
        print("配置文件：" + str(CONFIG_FILE))
        for key, label in LABELS:
            val = mask_key(cfg.get(key, "")) if "Key" in key else cfg.get(key, "")
            print("  %-32s %s" % (label + "：", val or "（未设置）"))
        return 0

    if args.reset:
        save_config({})
        print("已恢复默认配置。配置文件：" + str(CONFIG_FILE))
        return 0

    print("房语AI 自定义模型配置")
    print("说明：默认示例为 DeepSeek 网关；网关下挂 Claude / Codex 时，只改模型名即可。")
    print("直接回车表示保留当前值。配置文件：" + str(CONFIG_FILE))
    print("-" * 56)
    for key, label in LABELS:
        current = cfg.get(key, DEFAULT.get(key, ""))
        hint = mask_key(current) if "Key" in key else current
        try:
            answer = input("%s [%s]: " % (label, hint or "空")).strip()
        except EOFError:
            answer = ""
        if answer:
            cfg[key] = answer

    save_config(cfg)
    print("-" * 56)
    print("配置已保存到本机：" + str(CONFIG_FILE))
    print("文字模型：%s @ %s" % (cfg.get("textModel"), cfg.get("textBase")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
