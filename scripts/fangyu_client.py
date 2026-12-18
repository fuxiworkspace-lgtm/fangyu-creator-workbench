#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""房语AI 通用模型客户端：用本机自定义配置调用 OpenAI 兼容的文字/图片模型。

配置来自 ~/.fangyuai/config.json（由 scripts/authorize.py 或网页端「模型配置」写入）。
命令：
  chat   从标准输入读 JSON {"message":..., "system":...} 调用文字模型
  image  从标准输入读 JSON {"prompt":..., "size":...} 调用图片模型
  test   测试文字/图片模型连通性
  show   显示当前配置（密钥打码）
"""
from __future__ import annotations

from cli import ChineseArgumentParser, configure_streams
import json
import sys
import urllib.error
import urllib.request
from typing import Any
from config_store import load_config

sys.dont_write_bytecode = True
configure_streams()


def endpoint(base: str, path: str) -> str:
    base = (base or "").rstrip("/")
    if base.endswith("/v1") or base.endswith("/v1/"):
        return base.rstrip("/") + path
    return base + "/v1" + path


def post_json(base: str, key: str, path: str, payload: dict[str, Any], timeout: int = 120) -> tuple[int, Any, str]:
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    headers = {"Accept": "application/json", "Content-Type": "application/json; charset=utf-8",
               "User-Agent": "FangyuAI-Client/1.0"}
    if key:
        headers["Authorization"] = "Bearer " + key
    request = urllib.request.Request(endpoint(base, path), data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read()
            status = int(response.status)
    except urllib.error.HTTPError as exc:
        raw, status = exc.read(), int(exc.code)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise RuntimeError("网络异常：" + str(exc)) from exc
    text = raw.decode("utf-8", errors="replace")
    try:
        parsed: Any = json.loads(text) if text else None
    except json.JSONDecodeError:
        parsed = None
    return status, parsed, text


def pick_text(data: Any) -> str:
    if isinstance(data, dict):
        choices = data.get("choices")
        if isinstance(choices, list) and choices:
            msg = choices[0].get("message", {}) if isinstance(choices[0], dict) else {}
            content = msg.get("content") if isinstance(msg, dict) else None
            if isinstance(content, str):
                return content.strip()
        for key in ("text", "answer", "output", "response", "content"):
            if isinstance(data.get(key), str):
                return data[key].strip()
    return ""


def cmd_chat(cfg: dict[str, Any]) -> int:
    if not (cfg.get("textBase") and cfg.get("textKey") and cfg.get("textModel")):
        print("尚未配置文字模型，请先运行 authorize.py 或在网页端点「模型配置」。", file=sys.stderr)
        return 1
    try:
        incoming = json.load(sys.stdin)
    except json.JSONDecodeError as exc:
        raise RuntimeError("标准输入必须是单个 JSON 对象") from exc
    if not isinstance(incoming, dict):
        raise RuntimeError("标准输入必须是单个 JSON 对象")
    message = str(incoming.get("message", ""))
    system = str(incoming.get("system", "")) or None
    messages: list[dict[str, str]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": message})
    payload = {"model": cfg["textModel"], "messages": messages, "temperature": 0.7, "stream": False}
    status, data, raw = post_json(cfg["textBase"], cfg["textKey"], "/chat/completions", payload)
    if not (200 <= status < 300):
        print("调用失败 HTTP %d：%s" % (status, raw[:300]), file=sys.stderr)
        return 1
    text = pick_text(data)
    if not text:
        print("模型返回空内容：" + raw[:300], file=sys.stderr)
        return 1
    print(text)
    return 0


def cmd_image(cfg: dict[str, Any]) -> int:
    if not (cfg.get("imageBase") and cfg.get("imageKey") and cfg.get("imageModel")):
        print("尚未配置图片模型，请先运行 authorize.py 或在网页端点「模型配置」。", file=sys.stderr)
        return 1
    try:
        incoming = json.load(sys.stdin)
    except json.JSONDecodeError as exc:
        raise RuntimeError("标准输入必须是单个 JSON 对象") from exc
    prompt = str(incoming.get("prompt", "")) if isinstance(incoming, dict) else ""
    size = str(incoming.get("size", "1024x1024")) if isinstance(incoming, dict) else "1024x1024"
    payload = {"model": cfg["imageModel"], "prompt": prompt, "n": 1, "size": size, "response_format": "url"}
    status, data, raw = post_json(cfg["imageBase"], cfg["imageKey"], "/images/generations", payload, timeout=180)
    if not (200 <= status < 300):
        print("生图失败 HTTP %d：%s" % (status, raw[:300]), file=sys.stderr)
        return 1
    arr = data.get("data", []) if isinstance(data, dict) else []
    url = ""
    if arr and isinstance(arr[0], dict):
        url = arr[0].get("url", "")
        if not url and arr[0].get("b64_json"):
            url = "data:image/png;base64," + arr[0]["b64_json"]
    if not url:
        print("图片接口未返回链接：" + raw[:300], file=sys.stderr)
        return 1
    print(url)
    return 0


def cmd_test(cfg: dict[str, Any], which: str) -> int:
    if which in ("text", "all"):
        status, _, raw = post_json(cfg["textBase"], cfg["textKey"], "/chat/completions",
                                   {"model": cfg["textModel"], "messages": [{"role": "user", "content": "ping"}], "max_tokens": 5}, timeout=30)
        print("文字模型 %s：HTTP %d %s" % (cfg.get("textModel"), status, "OK" if 200 <= status < 300 else raw[:120]))
    if which in ("image", "all"):
        status, _, raw = post_json(cfg["imageBase"], cfg["imageKey"], "/images/generations",
                                   {"model": cfg["imageModel"], "prompt": "test", "n": 1, "size": "256x256"}, timeout=30)
        print("图片模型 %s：HTTP %d %s" % (cfg.get("imageModel"), status, "OK" if 200 <= status < 300 else raw[:120]))
    return 0


def main() -> int:
    parser = ChineseArgumentParser(description="房语AI 通用模型客户端（OpenAI 兼容）")
    sub = parser.add_subparsers(dest="command", required=True, title="操作命令", metavar="操作")
    sub.add_parser("chat", help="调用文字模型，输入 JSON {\"message\":...,\"system\":...}")
    sub.add_parser("image", help="调用图片模型，输入 JSON {\"prompt\":...,\"size\":...}")
    t = sub.add_parser("test", help="测试模型连通性")
    t.add_argument("which", nargs="?", default="all", choices=["text", "image", "all"], help="要测试的模型，默认 all")
    sub.add_parser("show", help="显示当前配置（密钥打码）")
    args = parser.parse_args()
    cfg = load_config()
    try:
        if args.command == "chat":
            return cmd_chat(cfg)
        if args.command == "image":
            return cmd_image(cfg)
        if args.command == "test":
            return cmd_test(cfg, args.which)
        print("配置文件：" + str(__import__("config_store").CONFIG_FILE))
        for key in ("textBase", "textModel", "imageBase", "imageModel", "videoBase", "videoModel"):
            print("  %-12s %s" % (key + "：", cfg.get(key) or "（未设置）"))
        for key in ("textKey", "imageKey", "videoKey"):
            from config_store import mask_key
            print("  %-12s %s" % (key + "：", mask_key(cfg.get(key, ""))))
        return 0
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
