# -*- coding: utf-8 -*-
"""
抖音作品口播自动提取（本地语音转写）
================================================
流程：
  1) 连已登录的调试浏览器（CDP 9222），打开作品页，拦截抖音详情接口拿到作品详情
  2) 从详情里取音频/视频地址并下载（优先原声音频，取不到再用视频音轨）
  3) 用 ffmpeg 转 16k 单声道 wav
  4) 用 sherpa-onnx SenseVoice 本地转写（离线、免费、不限时长）

用法：
  python _asr.py --id 7578077776331279654 --out r.json
  python _asr.py --url "https://www.douyin.com/video/xxx" --out r.json
  python _asr.py --audio song.mp3            # 只转写本地音频

输出 JSON：{"ok":true,"text":"...","dur":123.4,"source":"music|video","file":"..."}
"""
import asyncio, sys, os, json, time, argparse, subprocess, shutil, wave, array, glob, re

# ffmpeg 子进程不弹黑色控制台窗口（父进程为隐藏后台服务时，孙进程默认会新建控制台）
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if sys.platform == "win32" else 0

HERE = os.path.dirname(os.path.abspath(__file__))
CDP = "http://127.0.0.1:9222"
AUDIO_DIR = os.path.join(HERE, "_audio")
MODEL_DIR = os.path.join(HERE, "_models", "sense-voice")
MODEL = os.path.join(MODEL_DIR, "model.int8.onnx")
TOKENS = os.path.join(MODEL_DIR, "tokens.txt")
ASRLIB = os.path.join(HERE, "_asrlib")
MAX_DOWNLOAD = 48 * 1024 * 1024
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def log(msg):
    sys.stderr.write(str(msg) + "\n")
    sys.stderr.flush()


# ---------------- ffmpeg ----------------
def find_ffmpeg():
    p = shutil.which("ffmpeg")
    if p:
        return p
    cands = []
    home = os.path.expanduser("~")
    cands += glob.glob(os.path.join(home, "WorkBuddy", "*", "tools", "ffmpeg", "bin", "ffmpeg.exe"))
    cands += [
        os.path.join(HERE, "_bin", "ffmpeg.exe"),
        os.path.join(HERE, "_bin", "ffmpeg"),
        r"C:\ffmpeg\bin\ffmpeg.exe",
    ]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def to_wav(src, dst, ffmpeg):
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", src, "-vn",
           "-ac", "1", "-ar", "16000", "-acodec", "pcm_s16le", dst]
    p = subprocess.run(cmd, capture_output=True, timeout=600, creationflags=NO_WINDOW)
    if p.returncode != 0 or not os.path.exists(dst):
        raise RuntimeError("音频转码失败：" + (p.stderr or b"").decode("utf-8", "ignore")[:200])
    return dst


def wav_duration(path):
    try:
        with wave.open(path, "rb") as f:
            return f.getnframes() / float(f.getframerate())
    except Exception:
        return 0.0


# ---------------- 转写 ----------------
def split_points(samples, sr, chunk=20.0, window=1.5):
    """按 20 秒切，在切点附近找能量最低处，避免切断词。"""
    n = len(samples)
    step = int(chunk * sr)
    if n <= step:
        return [0, n]
    pts = [0]
    pos = step
    while pos < n - sr:
        half = int(window * sr)
        a, b = max(0, pos - half), min(n, pos + half)
        best, bestv = pos, None
        blk = 240  # 15ms 一窗
        for i in range(a, b - blk, blk):
            v = 0
            for s in samples[i:i + blk:4]:
                v += abs(s)
            if bestv is None or v < bestv:
                bestv, best = v, i
        pts.append(best)
        pos = best + step
    pts.append(n)
    return pts


def transcribe(wav_path):
    sys.path.insert(0, ASRLIB)
    import sherpa_onnx
    if not (os.path.isfile(MODEL) and os.path.isfile(TOKENS)):
        raise RuntimeError("语音模型缺失：请先下载模型到 _models/sense-voice")
    rec = sherpa_onnx.OfflineRecognizer.from_sense_voice(
        model=MODEL, tokens=TOKENS, num_threads=4, use_itn=True, language="zh", debug=False)
    with wave.open(wav_path, "rb") as f:
        sr = f.getframerate()
        nch = f.getnchannels()
        raw = f.readframes(f.getnframes())
    if nch != 1:
        raise RuntimeError("wav 需要单声道")
    samples = array.array("h")
    samples.frombytes(raw)
    total = len(samples)
    pts = split_points(samples, sr)
    out = []
    for i in range(len(pts) - 1):
        seg = list(samples[pts[i]:pts[i + 1]])
        if not seg:
            continue
        st = rec.create_stream()
        st.accept_waveform(sr, seg)
        rec.decode_stream(st)
        t = (st.result.text or "").strip()
        if t:
            out.append(t)
    return "".join(out), total / float(sr)


# ---------------- 抖音详情 ----------------
async def fetch_media(vid, url, only_video=False):
    from playwright.async_api import async_playwright
    target = url or ("https://www.douyin.com/video/" + str(vid))
    holder = {"aw": None}
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(CDP)
        ctx = browser.contexts[0]
        pg = ctx.pages[0] if ctx.pages else await ctx.new_page()

        async def on_resp(resp):
            u = resp.url
            if "aweme" not in u or ("/detail/" not in u and "aweme/post" not in u):
                return
            try:
                j = await resp.json()
            except Exception:
                return
            aw = j.get("aweme_detail")
            if not aw:
                lst = j.get("aweme_list") or []
                for a in lst:
                    if str(a.get("aweme_id")) == str(vid):
                        aw = a
                        break
            if aw and aw.get("video"):
                holder["aw"] = aw

        pg.on("response", on_resp)
        try:
            await pg.goto(target, wait_until="domcontentloaded", timeout=30000)
            await pg.wait_for_timeout(4500)
        except Exception as e:
            log("页面打开异常：" + str(e)[:120])

        if not holder["aw"]:
            try:
                js = ("() => { try { var r=window._ROUTER_DATA; if(!r) return '';"
                      " var s=JSON.stringify(r); return s.length>4000000?'':s; } catch(e){ return '' } }")
                raw = await pg.evaluate(js)
                if raw:
                    data = json.loads(raw)
                    stack = [data]
                    while stack:
                        cur = stack.pop()
                        if isinstance(cur, dict):
                            if cur.get("aweme_id") and isinstance(cur.get("video"), dict):
                                holder["aw"] = cur
                                break
                            stack.extend(cur.values())
                        elif isinstance(cur, list):
                            stack.extend(cur)
            except Exception as e:
                log("ROUTER_DATA 解析失败：" + str(e)[:120])

        aw = holder["aw"]
        if not aw:
            await browser.close()
            raise RuntimeError("没拿到作品详情（可能未登录或作品已删除）")

        v = aw.get("video") or {}
        dur = float(v.get("duration") or 0) / 1000.0
        picks = []
        m = aw.get("music") or {}
        if not only_video:
            for u in ((m.get("play_url") or {}).get("url_list") or []):
                picks.append(("music", u))
        brs = v.get("bit_rate") or []
        brs = sorted([b for b in brs if (b.get("play_addr") or {}).get("url_list")],
                     key=lambda b: b.get("bit_rate") or 0)
        for b in brs[:2]:
            for u in (b["play_addr"]["url_list"] or [])[:1]:
                picks.append(("video", u))
        if not brs:
            for u in ((v.get("play_addr") or {}).get("url_list") or [])[:1]:
                picks.append(("video", u))

        os.makedirs(AUDIO_DIR, exist_ok=True)
        saved = None
        for kind, u in picks:
            try:
                r = await ctx.request.get(u, headers={"Referer": "https://www.douyin.com/",
                                                     "User-Agent": UA}, timeout=120000)
                if not r.ok:
                    log("%s 下载失败 HTTP %s" % (kind, r.status))
                    continue
                body = await r.body()
                if len(body) < 2000 or len(body) > MAX_DOWNLOAD:
                    log("%s 体积不合适：%d" % (kind, len(body)))
                    continue
                ext = ".mp4" if kind == "video" else ".m4a"
                path = os.path.join(AUDIO_DIR, "%s_%s%s" % (vid or "x", kind, ext))
                with open(path, "wb") as f:
                    f.write(body)
                saved = (kind, path, len(body), dur)
                break
            except Exception as e:
                log("%s 下载异常：%s" % (kind, str(e)[:120]))
        await browser.close()
        if not saved:
            raise RuntimeError("没能下载到音频/视频文件")
        return saved


# ---------------- 主流程 ----------------
def run(args):
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("找不到 ffmpeg，无法解码音频（把 ffmpeg.exe 放到 _抓取工具/_bin 下即可）")
    meta = {}
    if args.audio:
        src_kind, src_path, dur = "local", os.path.abspath(args.audio), 0.0
    else:
        src_kind, src_path, size, dur = asyncio.run(fetch_media(args.id, args.url))
        log("已下载 %s %.1fMB" % (src_kind, size / 1048576.0))
    wav = os.path.join(AUDIO_DIR, os.path.splitext(os.path.basename(src_path))[0] + ".wav")
    os.makedirs(AUDIO_DIR, exist_ok=True)
    to_wav(src_path, wav, ffmpeg)
    wdur = wav_duration(wav)
    if dur and src_kind == "music" and abs(wdur - dur) > 8:
        # 原声只是 BGM，长度对不上 -> 改用视频音轨
        log("原声时长 %.1fs 与视频 %.1fs 不符，改用视频音轨" % (wdur, dur))
        k2, p2, s2, d2 = asyncio.run(fetch_media(args.id, args.url, only_video=True))
        to_wav(p2, wav, ffmpeg)
        src_kind, src_path, wdur = k2, p2, wav_duration(wav)
    t0 = time.time()
    text, sdur = transcribe(wav)
    return {"ok": True, "text": text, "dur": round(sdur, 1), "source": src_kind,
            "file": src_path, "still": round(time.time() - t0, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", default="")
    ap.add_argument("--url", default="")
    ap.add_argument("--audio", default="")
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    try:
        r = run(a)
    except Exception as e:
        r = {"ok": False, "error": "%s: %s" % (type(e).__name__, str(e)[:300])}
    s = json.dumps(r, ensure_ascii=False)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(s)
    else:
        sys.stdout.write(s)


if __name__ == "__main__":
    main()
