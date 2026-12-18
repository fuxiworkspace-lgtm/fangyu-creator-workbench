# -*- coding: utf-8 -*-
"""
抖音主题真实数据抓取器（通用）
================================================
输入任意主题，连接已扫码登录的调试浏览器（CDP 9222），
监听抖音搜索页的原生接口 general/search/single，抓取该主题下的
真实账号（昵称 / sec_uid 主页 / 领域标签）和真实作品
（标题 / 点赞 / 评论 / 收藏 / 转发 / 视频 ID / 发布日期），
输出标准数据池 JSON，供工作台注入使用。

不伪造请求、不截图 OCR、不绕过风控：所有数据都来自页面自己发起的原生响应。

用法：
  python douyin_grab.py "餐饮主播"
  python douyin_grab.py "亲子育儿" --scroll 6 --out mydata.json
  python douyin_grab.py "某账号名" --user-url "https://www.douyin.com/user/XXXX" --out u.json
    （主页追新模式：进该账号主页，抓最新发布作品，用于监控账号追新）

前置条件：
  1) 已用 _douyin_profile 启动带 --remote-debugging-port=9222 的 Chrome
  2) 已在该 Chrome 里扫码登录抖音（cookie 有效）
"""
import asyncio, sys, json, time, argparse, urllib.parse, datetime, os, re
from playwright.async_api import async_playwright

CDP = "http://127.0.0.1:9222"
SEARCH_API = "/aweme/v1/web/general/search/single/"
POST_API = "/aweme/v1/web/aweme/post/"
COMMENT_TOP_N = 8      # 对点赞最高的前 N 条作品抓高赞评论
COMMENT_KEEP = 5       # 每条作品保留的高赞评论条数


def num(v):
    try:
        return int(v or 0)
    except Exception:
        return 0


def cover_of(aw):
    """取作品封面图地址（详情/搜索接口都带 video.cover，优先静态封面）。"""
    v = aw.get("video") or {}
    for key in ("cover", "origin_cover", "dynamic_cover"):
        for u in (((v.get(key) or {}).get("url_list")) or []):
            if u and str(u).startswith("http"):
                return str(u).replace("http://", "https://")
    return ""


def audio_of(aw):
    """取作品原声直链（公开 CDN 的 mp3/m4a），作为抓取数据的音频元数据保留。"""
    m = aw.get("music") or {}
    for u in ((m.get("play_url") or {}).get("url_list") or []):
        if u and str(u).startswith("http"):
            return str(u).replace("http://", "https://")
    return ""


def ts_to_date(ct):
    try:
        return datetime.datetime.fromtimestamp(int(ct)).strftime("%Y-%m-%d")
    except Exception:
        return ""


async def fetch_comments(ranked):
    """对点赞 Top N 的作品逐条打开视频页，拦截页面自己发起的原生评论接口，
    取高赞评论。不伪造请求（评论接口有签名校验，只能由页面发起）。
    失败静默跳过（cm 字段缺失即表示没抓到，不影响主流程）。"""
    flat = []
    for _nick, ws in ranked:
        flat.extend(ws)
    flat.sort(key=lambda x: x.get("l", 0), reverse=True)
    targets = [w for w in flat if w.get("id")][:COMMENT_TOP_N]
    if not targets:
        return 0
    ok = 0
    batches = []
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(CDP)
        ctx = browser.contexts[0]
        pg = ctx.pages[0] if ctx.pages else await ctx.new_page()

        async def on_resp(resp):
            if "/aweme/v1/web/comment/list/" not in resp.url:
                return
            try:
                j = await resp.json()
            except Exception:
                return
            if j.get("comments"):
                batches.append(j)

        pg.on("response", on_resp)
        for w in targets:
            batches.clear()
            try:
                await pg.goto("https://www.douyin.com/video/" + w["id"],
                              wait_until="domcontentloaded", timeout=25000)
                await pg.wait_for_timeout(3500)
                cmts = []
                for j in batches:
                    for c in (j.get("comments") or []):
                        t = (c.get("text") or "").strip()
                        if t:
                            cmts.append({"t": t, "d": num(c.get("digg_count"))})
                if cmts:
                    cmts.sort(key=lambda c: c.get("d", 0), reverse=True)
                    w["cm"] = [c["t"] for c in cmts[:COMMENT_KEEP]]
                    ok += 1
            except Exception:
                pass
        await browser.close()
    return ok


def build_cats(text, theme, extra=None):
    """从作品标题+主题提炼领域标签，用于工作台的主题匹配。"""
    base = ["餐饮", "美食", "主播", "直播", "创业", "探店", "短视频", "运营", "获客", "引流",
            "门店", "实体店", "团购", "老板娘", "话术", "火锅", "烧烤", "带货", "测评",
            "育儿", "亲子", "儿童", "宝宝", "母婴", "早教", "阅读", "绘本",
            "穿搭", "服装", "外套", "男装", "女装", "搭配",
            "家居", "租房", "改造", "装修", "收纳",
            "AI", "工具", "数码", "科技", "效率", "提效", "软件",
            "旅行", "城市", "漫游", "vlog", "存钱", "理财"]
    cats = []
    if theme:
        cats.append(theme)  # 主题全文命中
    for k in base:
        if k in text or k in str(theme):
            cats.append(k)
    for k in (extra or []):
        if k and k not in cats:
            cats.append(k)
    # 去重保序
    seen = set()
    return [c for c in cats if not (c in seen or seen.add(c))]


async def grab(theme, scrolls=5, headless_cdp=True):
    raw_batches = []
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(CDP)
        ctx = browser.contexts[0]
        pg = ctx.pages[0] if ctx.pages else await ctx.new_page()

        async def on_resp(resp):
            if SEARCH_API not in resp.url:
                return
            try:
                j = await resp.json()
            except Exception:
                return
            if j.get("status_code") == 0 and j.get("data"):
                raw_batches.append(j)

        pg.on("response", on_resp)
        url = "https://www.douyin.com/search/" + urllib.parse.quote(theme) + "?type=general"
        await pg.goto(url, wait_until="domcontentloaded", timeout=30000)
        await pg.wait_for_timeout(5500)
        for _ in range(int(scrolls)):
            await pg.mouse.wheel(0, 2600)
            await pg.wait_for_timeout(2200)
        # 断开连接：CDP 模式下 close() 只断 Playwright 连接，不终止 Chrome 进程
        await browser.close()

    works = {}
    accmeta = {}
    for j in raw_batches:
        for item in (j.get("data") or []):
            if item.get("type") != 1:
                continue
            aw = item.get("aweme_info") or {}
            aid = aw.get("aweme_id")
            desc = (aw.get("desc") or "").strip()
            if not aid or not desc:
                continue  # 跳过无标题的广告卡/占位卡
            author = aw.get("author") or {}
            nick = (author.get("nickname") or "").strip()
            sec = author.get("sec_uid") or ""
            st = aw.get("statistics") or {}
            w = {"t": desc, "l": num(st.get("digg_count")), "c": num(st.get("comment_count")),
                 "f": num(st.get("collect_count")), "s": num(st.get("share_count")),
                 "id": aid, "at": ts_to_date(aw.get("create_time")),
                 "cov": cover_of(aw), "audio": audio_of(aw)}
            if nick:
                works.setdefault(nick, []).append(w)
                if sec:
                    accmeta[nick] = sec

    for nick in works:
        works[nick].sort(key=lambda x: x["l"], reverse=True)
    ranked = sorted(works.items(),
                    key=lambda kv: max((w["l"] for w in kv[1]), default=0), reverse=True)

    # 对点赞最高的前 N 条作品抓高赞评论（页面内原生接口，带登录态）
    await fetch_comments(ranked)

    accounts = []
    for nick, ws in ranked:
        sec = accmeta.get(nick, "")
        if not sec:
            continue
        text = " ".join(w["t"] for w in ws)
        accounts.append({
            "name": nick, "plat": "抖音",
            "url": "https://www.douyin.com/user/" + sec,
            "note": "真实账号 · 搜索「%s」命中" % theme,
            "cats": build_cats(text, theme),
        })

    out_works = {nick: ws[:8] for nick, ws in ranked}
    return {
        "theme": theme,
        "accounts": accounts,
        "works": out_works,
        "stat": {
            "batches": len(raw_batches),
            "raw_items": sum(len(j.get("data") or []) for j in raw_batches),
            "accounts": len(accounts),
            "works": sum(len(v) for v in out_works.values()),
            "grabbed_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        },
    }


async def grab_user(user_url, fallback_name="", scrolls=2):
    """主页追新模式：进指定账号主页，监听原生作品接口，抓最新发布作品。
    输出结构与主题搜索模式一致，工作台可直接复用合并逻辑。"""
    raw = []
    nick = ""
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(CDP)
        ctx = browser.contexts[0]
        pg = ctx.pages[0] if ctx.pages else await ctx.new_page()

        async def on_resp(resp):
            if POST_API not in resp.url:
                return
            try:
                j = await resp.json()
            except Exception:
                return
            if j.get("aweme_list"):
                raw.append(j)

        pg.on("response", on_resp)
        await pg.goto(user_url, wait_until="domcontentloaded", timeout=30000)
        await pg.wait_for_timeout(5500)
        try:
            nick = (await pg.evaluate(
                "() => { var e = document.querySelector('[data-e2e=\"profile-header\"] h1')"
                " || document.querySelector('h1');"
                " return e ? e.textContent.trim() : ''; }")) or ""
        except Exception:
            nick = ""
        for _ in range(int(scrolls)):
            await pg.mouse.wheel(0, 2800)
            await pg.wait_for_timeout(2000)
        await browser.close()

    name = nick or fallback_name or "该账号"
    m = re.search(r"/user/([A-Za-z0-9_-]+)", user_url)
    sec = m.group(1) if m else ""
    seen = {}
    for j in raw:
        for aw in (j.get("aweme_list") or []):
            aid = aw.get("aweme_id")
            desc = (aw.get("desc") or "").strip()
            if not aid or not desc or aid in seen:
                continue
            st = aw.get("statistics") or {}
            seen[aid] = {"t": desc, "l": num(st.get("digg_count")),
                         "c": num(st.get("comment_count")),
                         "f": num(st.get("collect_count")),
                         "s": num(st.get("share_count")),
                         "id": aid, "at": ts_to_date(aw.get("create_time")),
                         "cov": cover_of(aw), "audio": audio_of(aw)}
    ws = sorted(seen.values(), key=lambda x: x.get("l", 0), reverse=True)[:12]
    cats = build_cats(" ".join(w["t"] for w in ws), fallback_name)
    return {
        "theme": name + " 的最新作品",
        "accounts": [{"name": name, "plat": "抖音", "url": user_url,
                      "note": "真实账号 · 主页最新作品", "cats": cats}],
        "works": {name: ws},
        "stat": {"batches": len(raw), "accounts": 1 if ws else 0,
                 "works": len(ws),
                 "grabbed_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("theme", help="搜索主题，如：餐饮主播；主页模式下传账号名")
    ap.add_argument("--scroll", type=int, default=5, help="滚动加载次数（越多数据越多）")
    ap.add_argument("--user-url", default="", help="主页追新模式：账号主页 URL")
    ap.add_argument("--out", default="", help="输出 JSON 路径")
    args = ap.parse_args()

    if args.user_url:
        data = asyncio.run(grab_user(args.user_url, args.theme, args.scroll))
    else:
        data = asyncio.run(grab(args.theme, args.scroll))
    out = args.out or ("%s_data.json" % args.theme)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print("主题:", data["theme"])
    print("统计:", json.dumps(data["stat"], ensure_ascii=False))
    print("输出:", os.path.abspath(out))
    # 便于查看的摘要
    print("\n账号样例:")
    for a in data["accounts"][:5]:
        print("  -", a["name"], "|", a["url"][:60])
    print("作品样例:")
    for name, ws in list(data["works"].items())[:3]:
        if ws:
            print("  -", name, "->", ws[0]["t"][:44], "| 赞", ws[0]["l"])


if __name__ == "__main__":
    main()
