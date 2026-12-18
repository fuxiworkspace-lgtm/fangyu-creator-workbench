# -*- coding: utf-8 -*-
"""独立进程：连 CDP 读抖音 cookie 判断登录态。输出 JSON，不打印凭据。
   统一用 async playwright，与 douyin_grab.py 一致，避免 sync/async driver 混用。"""
import sys, json, asyncio
from playwright.async_api import async_playwright

CDP = "http://127.0.0.1:9222"
KEY = {"sessionid", "sessionid_ss", "sid_tt", "uid_tt"}

async def main():
    try:
        async with async_playwright() as p:
            b = await p.chromium.connect_over_cdp(CDP)
            cookies = await b.contexts[0].cookies()
            names = {c["name"] for c in cookies if "douyin.com" in c.get("domain", "")}
            await b.close()
        print(json.dumps({"ok": True, "logged": bool(names & KEY)}))
    except Exception as e:
        print(json.dumps({"ok": False, "error": str(e)[:200]}))

if __name__ == "__main__":
    asyncio.run(main())
