# -*- coding: utf-8 -*-
"""日志选中/复制真机测试：模拟鼠标拖选 + 真实 Ctrl+C，然后读剪贴板并截图。"""
from __future__ import annotations

import os
import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path

os.environ["SPARK_NO_SCHEDULER"] = "1"

from PIL import ImageGrab

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from spark.config import load_config
from spark.logs import Logger
from spark.state import StateStore
from spark.ui import SparkApp

SHOT = BASE / "logs" / "screenshots" / "log-select.png"


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="spark-sel-"))
    cfg = load_config(BASE / "config.json")
    cfg["friends"] = [
        {"id": "u1", "name": "小鱼干", "note": "大学同学", "enabled": True},
        {"id": "u2", "name": "阿哲", "note": "打球", "enabled": True},
        {"id": "u3", "name": "老王", "note": "", "enabled": False},
    ]
    store = StateStore(tmp / "state.json")
    logger = Logger(tmp / "logs", echo=False)
    root = tk.Tk()
    app = SparkApp(root, BASE, cfg, store, logger)

    for i in range(10):
        logger.info("演示日志 %d：正在给「小鱼干」发送第 %d 条消息" % (i + 1, i + 1))
    logger.warn("演示警告：页面元素未匹配，重试 1 次")
    logger.error("演示错误：登录态失效")
    for _ in range(90):
        root.update()
        time.sleep(0.05)

    txt = app.txt_log
    txt.focus_set()
    root.update()

    # 第 2 行到第 4 行拖选
    start_bbox = txt.bbox("2.0")
    end_bbox = txt.bbox("4.end")
    print("bbox", start_bbox, end_bbox)
    x0, y0 = start_bbox[0] + 1, start_bbox[1] + start_bbox[3] // 2
    x1, y1 = end_bbox[0], end_bbox[1] + end_bbox[3] // 2
    txt.event_generate("<Button-1>", x=x0, y=y0)
    root.update()
    for step in range(1, 9):
        txt.event_generate("<B1-Motion>", x=x0 + (x1 - x0) * step // 8,
                           y=y0 + (y1 - y0) * step // 8)
        root.update()
        time.sleep(0.01)
    txt.event_generate("<ButtonRelease-1>", x=x1, y=y1)
    root.update()

    try:
        selected = txt.get("sel.first", "sel.last")
    except tk.TclError:
        selected = ""
    print("selected_len", len(selected))
    print("selected_head", selected.splitlines()[0] if selected else "")

    # 真实 Ctrl+C 事件
    txt.event_generate("<Control-Key-c>")
    root.update()
    time.sleep(0.1)
    try:
        clip = root.clipboard_get()
    except tk.TclError:
        clip = ""
    print("clipboard_len", len(clip))
    print("clipboard_match", clip == selected)

    # Ctrl+A 全选
    txt.event_generate("<Control-Key-a>")
    root.update()
    try:
        all_len = len(txt.get("sel.first", "sel.last"))
    except tk.TclError:
        all_len = 0
    print("select_all_len", all_len)

    # Ctrl+X 必须被拦住（不能删日志）
    before = len(txt.get("1.0", "end-1c"))
    txt.event_generate("<Control-Key-x>")
    root.update()
    after = len(txt.get("1.0", "end-1c"))
    print("ctrl_x_blocked", before == after)

    root.update()
    time.sleep(0.2)
    root.update()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    w, h = root.winfo_width(), root.winfo_height()
    SHOT.parent.mkdir(parents=True, exist_ok=True)
    full = ImageGrab.grab()
    scale = full.width / root.winfo_screenwidth()
    full.crop((int(x * scale), int(y * scale), int((x + w) * scale), int((y + h) * scale))).save(SHOT)
    print("shot", SHOT)

    app.scheduler.stop()
    root.destroy()
    return 0 if (selected and clip == selected and all_len > 0 and before == after) else 1


if __name__ == "__main__":
    sys.exit(main())
