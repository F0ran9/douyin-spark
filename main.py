# -*- coding: utf-8 -*-
"""抖音续火花助手 —— 程序入口。

用法：
    python main.py            打开图形界面（默认）
    python main.py --login    打开浏览器扫码登录（登录态保存到本地）
    python main.py --status   检测登录态（无头，不弹窗口）
    python main.py --run-once 立即执行一轮（可配合 Windows 计划任务）
    python main.py --run-once --force      忽略「今日已发送」强制再发一次
    python main.py --run-once --only 张三 李四   只给指定好友发
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


def app_root() -> Path:
    """程序所在目录（打包成 exe 后是 exe 所在目录）。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def data_root() -> Path:
    """数据目录：优先放在 exe 旁边（绿色版），不可写时退回 %LOCALAPPDATA%。"""
    root = app_root()
    try:
        probe = root / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return root
    except Exception:
        fallback = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "DouyinSpark"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback


BASE = app_root()
STORE = data_root()
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from spark.config import load_config, save_config
from spark.engine import DouyinEngine, LoginRequired, run_batch
from spark.logs import Logger
from spark.state import StateStore, ensure_friend_ids


def bootstrap():
    cfg = load_config(STORE / "config.json")
    ensure_friend_ids(cfg.get("friends", []))
    save_config(STORE / "config.json", cfg)
    store = StateStore(STORE / "data" / "state.json")
    logger = Logger(STORE / "logs")
    run = store.run_info()
    if str(run.get("status") or "") == "running":
        # 上次异常退出（进程被杀/断电）留下的 running 标记会让今天的自动任务不触发
        logger.warn("检测到上一次执行没有正常结束，已重置今日状态")
        store.touch_run(status="failed")
    return cfg, store, logger


def main() -> int:
    parser = argparse.ArgumentParser(description="抖音自动续火花")
    parser.add_argument("--login", action="store_true", help="扫码登录")
    parser.add_argument("--status", action="store_true", help="检测登录状态")
    parser.add_argument("--run-once", action="store_true", help="立即执行一轮")
    parser.add_argument("--headless", action="store_true", help="本轮使用无头浏览器（不弹窗口）")
    parser.add_argument("--force", action="store_true", help="忽略今日已发送标记")
    parser.add_argument("--only", nargs="*", default=[], help="只给指定昵称发送")
    parser.add_argument("--dry-run", action="store_true",
                        help="试运行：只定位会话并填入文案，不真正发送")
    parser.add_argument("--list-conversations", action="store_true",
                        help="列出抖音会话列表（只读，不发送）")
    parser.add_argument("--no-alert", action="store_true",
                        help="登录失效时不弹窗/不发通知（只看日志和退出码）")
    args = parser.parse_args()

    cfg, store, logger = bootstrap()

    if args.list_conversations:
        engine = DouyinEngine(cfg, logger, STORE)
        try:
            engine.start(headless=True)
            engine.goto_chat()
            if not engine.is_logged_in():
                logger.warn("登录状态：未登录，请先执行 --login")
                return 2
            items = engine.list_conversations()
            logger.info("会话列表共 %d 个：" % len(items))
            for it in items:
                logger.info("· %s（火花 %s，%s）" % (it["name"], it["streak"] or "-",
                                                   it["time"] or "-"))
            return 0
        except Exception as exc:
            logger.error("读取会话失败：%s" % exc)
            return 1
        finally:
            engine.close()

    if args.status or args.login:
        engine = DouyinEngine(cfg, logger, STORE)
        try:
            engine.start(headless=not args.login)
            engine.goto_chat()
            if engine.is_logged_in():
                logger.info("登录状态：已登录")
                store.clear_login_expired()
                return 0
            logger.warn("登录状态：未登录")
            if args.login:
                engine.wait_login()
                logger.info("登录成功")
                store.clear_login_expired()
                return 0
            return 2
        except LoginRequired as exc:
            logger.error(str(exc))
            return 2
        except Exception as exc:
            logger.error("检测失败：%s" % exc)
            return 1
        finally:
            engine.close()

    if args.run_once:
        only_ids = []
        if args.only:
            import hashlib
            names = list(dict.fromkeys(args.only))
            known = {f.get("name") for f in cfg["friends"]}
            only_ids = [f["id"] for f in cfg["friends"] if f.get("name") in names]
            missing = [n for n in names if n not in known]
            for n in missing:
                fid = "cli-" + hashlib.md5(n.encode("utf-8")).hexdigest()[:8]
                cfg["friends"].append({"id": fid, "name": n, "enabled": True})
                only_ids.append(fid)
            if missing:
                logger.info("命令行指定的昵称不在名单里，已按临时对象处理：%s" % "、".join(missing))
            if not only_ids:
                logger.error("没有可用的昵称：%s" % "、".join(args.only))
                return 1
        store.touch_run(status="running")
        summary = run_batch(STORE, cfg, store, logger, only_ids=only_ids, force=args.force,
                            headless=True if args.headless else None, dry_run=args.dry_run)
        status = "failed" if (summary["failed"] or summary["login_required"]
                              or summary.get("structure_error")) else "done"
        store.touch_run(status=status)
        logger.info("完成：成功 %d，失败 %d，跳过 %d" % (
            len(summary["sent"]), len(summary["failed"]), len(summary["skipped"])))
        if summary["login_required"]:
            notify_cfg = cfg.get("notify") or {}
            from spark.notify import alert_login_expired
            alert_login_expired(
                STORE, store, logger, source="命令行/计划任务",
                popup=bool(notify_cfg.get("popup", True)) and not args.no_alert,
                silent=(not bool(notify_cfg.get("login_expired", True))) or bool(args.no_alert),
            )
        return 0 if not (summary["login_required"] or summary.get("structure_error")) else 2

    # 默认：图形界面
    try:
        from spark.ui import launch
    except Exception as exc:
        print("界面加载失败：%s" % exc)
        return 1
    launch(STORE, cfg, store, logger)
    return 0


def _report_fatal(exc: BaseException) -> None:
    """打包成无控制台的 exe 后，出错不能让用户看到「什么都没发生」。"""
    import traceback

    try:
        logdir = STORE / "logs"
        logdir.mkdir(parents=True, exist_ok=True)
        (logdir / "startup-error.log").write_text(
            "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)),
            encoding="utf-8",
        )
    except Exception:
        pass
    text = "程序启动失败：%s\n\n详细信息已写入：%s" % (exc, STORE / "logs" / "startup-error.log")
    try:
        import tkinter as tk
        from tkinter import messagebox
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("抖音续火花", text)
        root.destroy()
    except Exception:
        print(text, file=sys.stderr)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except BaseException as exc:  # noqa: BLE001 - 兜底，保证异常可见
        _report_fatal(exc)
        sys.exit(1)
