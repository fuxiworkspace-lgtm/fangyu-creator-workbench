# -*- coding: utf-8 -*-
"""
以「完全独立的后台进程」启动助手服务。
- DETACHED_PROCESS：进程脱离父终端，关闭命令行/脚本窗口也不会被带走，持久常驻。
- stdout/stderr 写入同目录 助手服务.log，便于排查；无黑窗口。
- 若服务已在运行则不重复启动。
"""
import subprocess, sys, os, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SERVICE = os.path.join(HERE, "助手服务.py")
LOG = os.path.join(HERE, "助手服务.log")
PING = "http://127.0.0.1:18766/ping"


def ping():
    try:
        with urllib.request.urlopen(PING, timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def quit_old():
    """请旧服务优雅退出，保证重新双击 bat 时加载的是最新代码（修复黑窗等问题后尤其需要）。"""
    try:
        with urllib.request.urlopen(PING.replace("/ping", "/quit"), timeout=2) as r:
            r.read()
    except Exception:
        pass
    # 等端口释放（最多 ~4 秒）
    for _ in range(20):
        time.sleep(0.2)
        if not ping():
            return True
    return False


def main():
    if ping():
        print("检测到旧服务在运行，正在停止并重启以加载最新代码…")
        if not quit_old():
            print("旧服务未能停止，请先到任务管理器结束 python 进程后重试。")
            return
    flags = 0
    env = dict(os.environ)
    env.setdefault("PYTHONUNBUFFERED", "1")  # 日志即时落盘，便于排查
    if sys.platform == "win32":
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
        # 尝试脱离父进程的作业对象（Job Object）：某些受管控环境会限制
        # 作业内子进程再创建孙进程（表现为退出码 5）；能脱离则彻底不受影响。
        try:
            flags |= subprocess.CREATE_BREAKAWAY_FROM_JOB
        except Exception:
            pass
    f = open(LOG, "a", encoding="utf-8", errors="ignore")
    f.write("\n===== 启动于 %s =====\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
    f.flush()
    try:
        subprocess.Popen(
            [sys.executable, SERVICE], cwd=HERE,
            creationflags=flags,
            env=env,
            stdin=subprocess.DEVNULL, stdout=f, stderr=f,
        )
    except Exception:
        # 作业对象不允许脱离时降级为普通启动
        flags &= ~getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)
        subprocess.Popen(
            [sys.executable, SERVICE], cwd=HERE,
            creationflags=flags,
            env=env,
            stdin=subprocess.DEVNULL, stdout=f, stderr=f,
        )
    f.close()
    for _ in range(20):
        time.sleep(0.5)
        if ping():
            print("助手服务已启动并常驻（无黑窗口）。")
            return
    print("已发出启动指令，但 10 秒内未探测到服务，请查看 助手服务.log。")


if __name__ == "__main__":
    main()
