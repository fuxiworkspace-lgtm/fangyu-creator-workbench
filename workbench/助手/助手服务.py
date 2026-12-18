# -*- coding: utf-8 -*-
"""
抖音一键抓取助手 · 本地后台服务
================================================
工作台点「按主题补充数据」时，通过本服务完成：
  1) 检查专用浏览器是否已扫码登录抖音
  2) 未登录 -> 独立进程拉起专用 Chrome 打开抖音，让用户扫码
  3) 已登录 -> 按主题抓抖音原生搜索接口的真实账号 + 作品
  4) 返回标准数据 JSON，工作台注入并显示

工作台是 file:// 静态页，用 <script src="http://127.0.0.1:18766/xxx"> 方式调用本服务
（script 标签不受 CORS 限制），服务端返回 JSONP 回调。

启动：双击同目录的「启动抓取助手.bat」，或 python 助手服务.py
停止：关闭窗口，或访问 /quit
"""
import http.server, urllib.parse, subprocess, sys, os, json, threading, time, glob

# Windows 下子进程一律不创建控制台窗口：服务是 DETACHED_PROCESS 隐藏启动的，
# 孙进程若用 python.exe/ffmpeg.exe 默认会各自弹一个黑色控制台窗口（登录检测每隔几秒
# 轮询一次，黑窗就一直闪）。CREATE_NO_WINDOW 只隐藏窗口，不影响 capture_output 与等待。
NO_WINDOW = 0
if sys.platform == "win32":
    NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

PORT = 18766
CDP = "http://127.0.0.1:9222"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)  # 创作工作台_品牌规范版
PROFILE = os.path.join(os.path.dirname(ROOT), "_douyin_profile")

CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    # 新用户机器常常只有 Edge（Chromium 内核，同样支持 CDP 9222）
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]

# 允许工作台来源（file:// 的 Origin 是 null，用 * 即可；script 标签不校验 CORS）
CORS = "*"


def child_python():
    """子进程解释器：优先用当前真实解释器（sys.executable）。
       PATH 里的 python.exe 常是 Windows 商店占位符，会起不来子进程。"""
    exe = sys.executable
    if exe and os.path.isfile(exe) and "WindowsApps" not in exe:
        return exe
    import shutil
    p = shutil.which("python")
    if p and "WindowsApps" not in p:
        return p
    return exe


def find_chrome():
    for p in CHROME_CANDIDATES:
        if p and os.path.isfile(p):
            return p
    return None


def launch_chrome(url="https://www.douyin.com"):
    """独立进程拉起带 9222 调试端口的专用 Chrome（窗口不自动关闭）。"""
    chrome = find_chrome()
    if not chrome:
        return False, "找不到 Chrome 或 Edge 浏览器，请先安装其一（抓取需要 Chromium 内核浏览器）"
    args = [chrome, "--remote-debugging-port=9222",
            "--user-data-dir=" + PROFILE,
            "--no-first-run", "--no-default-browser-check",
            "--disable-blink-features=AutomationControlled", url]
    try:
        # Windows 下用 CREATE_NEW_PROCESS_GROUP 独立进程组，避免随本服务退出被关
        creationflags = 0
        if sys.platform == "win32":
            creationflags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
        subprocess.Popen(args, creationflags=creationflags,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True, "已拉起专用浏览器，请在打开的抖音页面扫码登录"
    except Exception as e:
        return False, "拉起浏览器失败：%s" % e


def cdp_online():
    try:
        import urllib.request
        with urllib.request.urlopen(CDP + "/json/version", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


import threading, shutil
_CDP_LOCK = threading.Lock()   # 串行化所有连 CDP 的子进程，避免互相抢浏览器会话
_LOGIN_CACHE = {"t": 0, "v": False}

def _spawn(script, args, timeout):
    """统一子进程入口：用 PATH 里的 python，继承干净默认环境，返回 CompletedProcess。
       服务进程自身绝不 import playwright，所有 CDP 操作都在独立子进程里，互不污染。"""
    py = child_python()
    cmd = [py, os.path.join(HERE, script)] + list(args)
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                          encoding="utf-8", errors="ignore", creationflags=NO_WINDOW)
    # 退出码 5 且无错误输出 = 服务进程被上层「作业对象」限制，不允许再拉子进程。
    # 典型场景：服务是从聊天工具/终端里启动的，而不是从资源管理器双击 bat。
    if proc.returncode == 5 and not (proc.stderr or "").strip():
        proc.stderr = ("退出码5：助手服务被系统作业限制，不能启动子进程；"
                       "请从资源管理器双击「启动抓取助手.bat」重启助手后再试")
    return proc

def douyin_logged_in():
    """独立子进程读 cookie 判断登录态；缓存 4 秒。失败时保留上次结果，不写 false。"""
    if not cdp_online():
        return False
    now = time.time()
    if now - _LOGIN_CACHE["t"] < 4:
        return _LOGIN_CACHE["v"]
    with _CDP_LOCK:
        if time.time() - _LOGIN_CACHE["t"] < 4:
            return _LOGIN_CACHE["v"]
        for attempt in range(2):
            try:
                proc = _spawn("check_login.py", [], 15)
                obj = json.loads(proc.stdout.strip())
                if obj.get("ok"):
                    v = bool(obj.get("logged"))
                    _LOGIN_CACHE.update(t=time.time(), v=v)
                    return v
            except Exception as e:
                print("  [登录检测失败] rc=%s %s" % (getattr(proc, 'returncode', '?'), str(e)[:100]))
            time.sleep(0.6)
        return _LOGIN_CACHE["v"]


def do_grab(topic, scrolls=5):
    """独立子进程调用 douyin_grab.py 抓真实数据，返回标准 JSON。"""
    suffix = str(int(time.time() * 1000)) + str(threading.get_ident())
    out = os.path.join(HERE, "_tmp_result_%s.json" % suffix)
    try:
        with _CDP_LOCK:
            proc = _spawn("douyin_grab.py", [topic, "--scroll", str(scrolls), "--out", out], 120)
        if os.path.exists(out):
            with open(out, "r", encoding="utf-8") as f:
                data = json.load(f)
            os.remove(out)
            return True, data
        detail = (proc.stderr or proc.stdout or "").strip()[-300:] or ("退出码 %s" % proc.returncode)
        print("  [抓取失败] rc=%s stderr=%r" % (proc.returncode, (proc.stderr or "")[:200]))
        return False, {"error": "抓取失败：" + detail}
    except subprocess.TimeoutExpired:
        if os.path.exists(out):
            os.remove(out)
        return False, {"error": "抓取超时（>120秒），请检查浏览器"}
    except Exception as e:
        if os.path.exists(out):
            try: os.remove(out)
            except Exception: pass
        return False, {"error": "抓取异常：%s %s" % (type(e).__name__, str(e)[:300])}


def do_grab_user(url, name, scrolls=2):
    """主页追新模式：独立子进程调用 douyin_grab.py --user-url 抓账号最新作品。"""
    suffix = str(int(time.time() * 1000)) + str(threading.get_ident())
    out = os.path.join(HERE, "_tmp_result_%s.json" % suffix)
    try:
        with _CDP_LOCK:
            proc = _spawn("douyin_grab.py", [name, "--user-url", url,
                                             "--scroll", str(scrolls), "--out", out], 90)
        if os.path.exists(out):
            with open(out, "r", encoding="utf-8") as f:
                data = json.load(f)
            os.remove(out)
            return True, data
        detail = (proc.stderr or proc.stdout or "").strip()[-300:] or ("退出码 %s" % proc.returncode)
        print("  [追新失败] rc=%s stderr=%r" % (proc.returncode, (proc.stderr or "")[:200]))
        return False, {"error": "追新抓取失败：" + detail}
    except subprocess.TimeoutExpired:
        if os.path.exists(out):
            os.remove(out)
        return False, {"error": "追新抓取超时（>90秒），请检查浏览器"}
    except Exception as e:
        if os.path.exists(out):
            try: os.remove(out)
            except Exception: pass
        return False, {"error": "追新抓取异常：%s %s" % (type(e).__name__, str(e)[:300])}


def do_asr(vid, url=""):
    """提取口播：独立子进程下载作品音频并用本地模型转写。"""
    suffix = str(int(time.time() * 1000)) + str(threading.get_ident())
    out = os.path.join(HERE, "_tmp_asr_%s.json" % suffix)
    args = ["--out", out]
    if vid:
        args += ["--id", vid]
    else:
        args += ["--url", url]
    try:
        with _CDP_LOCK:
            proc = _spawn("_asr.py", args, 300)
        if os.path.exists(out):
            with open(out, "r", encoding="utf-8") as f:
                data = json.load(f)
            os.remove(out)
            return bool(data.get("ok")), data
        detail = (proc.stderr or proc.stdout or "").strip()[-300:] or ("退出码 %s" % proc.returncode)
        print("  [提取失败] rc=%s stderr=%r" % (proc.returncode, (proc.stderr or "")[:200]))
        return False, {"error": "提取失败：" + detail}
    except subprocess.TimeoutExpired:
        if os.path.exists(out):
            try: os.remove(out)
            except Exception: pass
        return False, {"error": "提取超时（>300秒），视频可能过长，请重试"}
    except Exception as e:
        if os.path.exists(out):
            try: os.remove(out)
            except Exception: pass
        return False, {"error": "提取异常：%s %s" % (type(e).__name__, str(e)[:200])}


def do_video(vid, url=""):
    """纯画面视频拆解：下载视频文件 → 上传房语AI temp/ → 返回素材 URL（不转写、不扣转写模型）。"""
    suffix = str(int(time.time() * 1000)) + str(threading.get_ident())
    out = os.path.join(HERE, "_tmp_video_%s.json" % suffix)
    args = ["--out", out]
    if vid:
        args += ["--id", vid]
    else:
        args += ["--url", url]
    try:
        with _CDP_LOCK:
            proc = _spawn("_video.py", args, 300)
        if os.path.exists(out):
            with open(out, "r", encoding="utf-8") as f:
                data = json.load(f)
            os.remove(out)
            return bool(data.get("ok")), data
        detail = (proc.stderr or proc.stdout or "").strip()[-400:] or ("退出码 %s" % proc.returncode)
        print("  [视频上传失败] rc=%s stderr=%r" % (proc.returncode, (proc.stderr or "")[:250]))
        return False, {"error": "视频上传失败：" + detail}
    except subprocess.TimeoutExpired:
        if os.path.exists(out):
            try: os.remove(out)
            except Exception: pass
        return False, {"error": "视频上传超时（>300秒），视频可能过长或网络慢"}
    except Exception as e:
        if os.path.exists(out):
            try: os.remove(out)
            except Exception: pass
        return False, {"error": "视频上传异常：%s %s" % (type(e).__name__, str(e)[:250])}


def jsonp(callback, payload):
    cb = callback or "__flHelperCb"
    # 仅允许安全回调名
    import re
    if not re.fullmatch(r"[A-Za-z_$][\w$]*(\.[A-Za-z_$][\w$]*)*", cb):
        cb = "__flHelperCb"
    body = ("%s(%s);" % (cb, json.dumps(payload, ensure_ascii=False))).encode("utf-8")
    return body


class Handler(http.server.BaseHTTPRequestHandler):
    def _send(self, body, ctype="application/javascript; charset=utf-8"):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Access-Control-Allow-Origin", CORS)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        cb = (qs.get("callback") or ["__flHelperCb"])[0]
        path = parsed.path

        if path == "/ping":
            self._send(jsonp(cb, {"ok": True, "service": "douyin-helper", "port": PORT}))
            return

        if path == "/diag":
            chk = os.path.join(HERE, "check_login.py")
            proc = subprocess.run([child_python(), chk], capture_output=True, text=True,
                                  timeout=15, encoding="utf-8", errors="ignore",
                                  creationflags=NO_WINDOW)
            self._send(jsonp(cb, {"ok": True, "exe": sys.executable, "here": HERE,
                                  "pyver": sys.version[:40], "cwd": os.getcwd(),
                                  "chk_stdout": (proc.stdout or "")[:400],
                                  "chk_stderr": (proc.stderr or "")[:400],
                                  "chk_rc": proc.returncode,
                                  "cached": _LOGIN_CACHE}))
            return

        if path == "/status":
            online = cdp_online()
            logged = douyin_logged_in() if online else False
            self._send(jsonp(cb, {"ok": True, "browser": online, "logged": logged}))
            return

        if path == "/login":
            ok, msg = launch_chrome()
            self._send(jsonp(cb, {"ok": ok, "msg": msg}))
            return

        if path == "/grab":
            topic = (qs.get("topic") or [""])[0].strip()
            if not topic:
                self._send(jsonp(cb, {"ok": False, "error": "主题为空"}))
                return
            if not douyin_logged_in():
                self._send(jsonp(cb, {"ok": False, "needLogin": True,
                                      "error": "抖音未登录，请先扫码"}))
                return
            ok, data = do_grab(topic)
            payload = {"ok": ok}
            if ok:
                payload["data"] = data
            else:
                payload["error"] = data.get("error", "抓取失败")
            self._send(jsonp(cb, payload))
            return

        if path == "/grabuser":
            url = (qs.get("url") or [""])[0].strip()
            name = (qs.get("name") or [""])[0].strip() or "该账号"
            if not url or "/user/" not in url:
                self._send(jsonp(cb, {"ok": False, "error": "需要账号主页 URL（含 /user/）"}))
                return
            if not douyin_logged_in():
                self._send(jsonp(cb, {"ok": False, "needLogin": True,
                                      "error": "抖音未登录，请先扫码"}))
                return
            ok, data = do_grab_user(url, name)
            payload = {"ok": ok}
            if ok:
                payload["data"] = data
            else:
                payload["error"] = data.get("error", "抓取失败")
            self._send(jsonp(cb, payload))
            return

        if path == "/asr":
            vid = (qs.get("id") or [""])[0].strip()
            url = (qs.get("url") or [""])[0].strip()
            if not vid and not url:
                self._send(jsonp(cb, {"ok": False, "error": "缺少作品 id"}))
                return
            if not cdp_online():
                self._send(jsonp(cb, {"ok": False, "needLogin": True,
                                      "error": "专用浏览器没打开，请先点「连接抖音」扫码登录"}))
                return
            ok, data = do_asr(vid, url)
            payload = {"ok": ok}
            if ok:
                payload.update(data)
            else:
                payload["error"] = data.get("error", "提取失败")
            self._send(jsonp(cb, payload))
            return

        if path == "/video":
            vid = (qs.get("id") or [""])[0].strip()
            url = (qs.get("url") or [""])[0].strip()
            if not vid and not url:
                self._send(jsonp(cb, {"ok": False, "error": "缺少作品 id"}))
                return
            if not cdp_online():
                self._send(jsonp(cb, {"ok": False, "needLogin": True,
                                      "error": "专用浏览器没打开，请先点「连接抖音」扫码登录"}))
                return
            ok, data = do_video(vid, url)
            payload = {"ok": ok}
            if ok:
                payload.update(data)
            else:
                payload["error"] = data.get("error", "视频上传失败")
            self._send(jsonp(cb, payload))
            return

        if path == "/quit":
            self._send(jsonp(cb, {"ok": True, "msg": "服务即将停止"}))
            threading.Thread(target=lambda: (time.sleep(0.3), self.server.shutdown()), daemon=True).start()
            return

        self._send(jsonp(cb, {"ok": False, "error": "未知接口"}))

    def log_message(self, fmt, *args):
        # 精简日志：只打印接口名
        try:
            path = str(args[0]).split('"')[1] if len(args) > 0 else ""
            if any(path.startswith("/" + x) for x in ["ping", "status", "login", "grab", "grabuser", "asr", "video", "quit"]):
                print("  [请求]", path)
        except Exception:
            pass


def main():
    print("=" * 54)
    print("  抖音一键抓取助手 · 本地服务已启动")
    print("  地址：http://127.0.0.1:%d" % PORT)
    print("  专用浏览器 profile：%s" % PROFILE)
    print("=" * 54)
    print("  保持此窗口打开，然后在工作台点「按主题补充数据」。")
    print("  停止：直接关闭本窗口，或访问 http://127.0.0.1:%d/quit" % PORT)
    print("-" * 54)
    try:
        # 多线程：/video、/asr 这类下载上传任务耗时 1–3 分钟，
        # 单线程会阻塞 ping 等其它请求，前端误判 no-service。
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
        srv.daemon_threads = True
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    except OSError as e:
        print("端口 %d 被占用，可能助手已在运行：%s" % (PORT, e))
        input("按回车退出…")


if __name__ == "__main__":
    main()
