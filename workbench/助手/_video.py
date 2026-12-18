# -*- coding: utf-8 -*-
"""
抖音视频 → 可供自定义多模态模型读取的画面素材
==================================================
改造说明：原版把视频上传到在线平台的临时素材目录换取公网 URL；
本版本已移除该在线依赖，改为把本地下载的视频转成 data URL 返回，
由网页端交给用户自己配置的视觉模型（OpenAI 兼容）读取画面。

若视频过大（默认 > 18MB，避免 base64 撑爆请求体），会明确报错并建议
改用「推断拆解」或直接贴文案，不上传任何第三方。

流程：
  1) 连已登录的调试浏览器（CDP 9222），拿视频 play_addr 并下载 mp4
     —— 复用 _asr.py 的 fetch_media(only_video=True)，不转写、不识别
  2) 读本地 mp4 → base64 → data:video/mp4;base64,...

用法：
  python _video.py --id 7578077776331279654 --out r.json
  python _video.py --url "https://www.douyin.com/video/xxx" --out r.json

输出 JSON：{"ok":true,"url":"data:video/mp4;base64,...","size":字节,"dur":秒}
失败：    {"ok":false,"error":"..."}
"""
import os, sys, json, argparse, asyncio, base64

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_B64_BYTES = 18 * 1024 * 1024  # base64 膨胀后约 24MB，多数网关可接受的上限


def log(msg):
    sys.stderr.write(str(msg) + "\n")
    sys.stderr.flush()


def run(args):
    import _asr

    # 1) 下载视频文件（只取视频，不下载原声、不转写）
    src_kind, src_path, size, dur = asyncio.run(_asr.fetch_media(args.id, args.url, only_video=True))
    log("已下载视频 %s %.1fMB" % (src_kind, size / 1048576.0))

    try:
        if size > MAX_B64_BYTES:
            raise RuntimeError(
                "视频 %.1fMB 超过本地转码上限 %dMB，请用「推断拆解」或手动贴文案。"
                % (size / 1048576.0, MAX_B64_BYTES // (1024 * 1024))
            )
        with open(src_path, "rb") as fh:
            b64 = base64.b64encode(fh.read()).decode("ascii")
        data_url = "data:video/mp4;base64," + b64
    finally:
        # 只删本脚本刚下载的这一个临时文件
        try:
            os.remove(src_path)
        except Exception:
            pass

    return {"ok": True, "url": data_url, "size": size, "dur": dur, "mode": "local-data-url"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", default="")
    ap.add_argument("--url", default="")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    try:
        if not args.id and not args.url:
            raise RuntimeError("缺少作品 id 或链接")
        data = run(args)
    except Exception as e:
        data = {"ok": False, "error": "%s: %s" % (type(e).__name__, str(e)[:400])}
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


if __name__ == "__main__":
    main()
