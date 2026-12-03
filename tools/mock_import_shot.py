# -*- coding: utf-8 -*-
"""用假数据渲染「从抖音导入会话」弹窗并截图，用于文档配图（不含任何真实昵称）。"""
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
import spark.ui as ui

SHOT = BASE / "docs" / "import-dialog.png"

FAKE_NAMES = [
    "小鱼干", "阿智", "橘子汽水", "Coco", "林深", "半夏", "南风",
    "一叶知秋", "Kiko", "老周", "糖豆", "山雨", "晓晓", "木木", "Vivi",
    "黑猫警长", "小满", "阿泽", "小胖", "初见",
]
FAKE_STREAKS = [743, 87, "-", 550, "重燃中 2/3", 607, 249, 313, 82, 615,
                564, 212, "-", 456, 120, 98, 175, 512, "-", 388]
FAKE_TIMES = ["11分钟前", "刚刚", "54分钟前", "21:19", "21:01", "昨天 22:40",
              "昨天 19:46", "昨天 18:02", "前天 23:15", "前天 20:05",
              "12/01 23:12", "12/01 18:20", "11/30 21:44", "11/30 09:12",
              "11/29 20:30", "11/29 12:05", "11/28 22:18", "11/28 07:40",
              "11/27 19:52", "11/27 11:26"]
FAKE_ITEMS = [
    {"name": n, "streak": FAKE_STREAKS[i], "time": FAKE_TIMES[i]}
    for i, n in enumerate(FAKE_NAMES)
]


def find_button(widget, prefix):
    for child in widget.winfo_children():
        if isinstance(child, tk.Button) and str(child.cget("text")).startswith(prefix):
            return child
        got = find_button(child, prefix)
        if got:
            return got
    return None


def find_widget(widget, cls):
    for child in widget.winfo_children():
        if isinstance(child, cls):
            return child
        got = find_widget(child, cls)
        if got:
            return got
    return None


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="spark-doc-"))
    cfg = load_config(BASE / "config.json")
    cfg["friends"] = []
    store = StateStore(tmp / "state.json")
    logger = Logger(tmp / "logs", echo=False)
    root = tk.Tk()
    app = ui.SparkApp(root, BASE, cfg, store, logger)
    root.update()

    app._show_import_dialog(FAKE_ITEMS)
    root.update()
    top = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)][-1]
    top.lift()
    top.attributes("-topmost", True)
    root.update()

    tree = find_widget(top, tk.ttk.Treeview)
    if tree is None:
        print("tree not found")
        return 1
    rows = tree.get_children()[:2]
    for r in rows:
        bbox = tree.bbox(r, "pick")
        tree.event_generate("<Button-1>", x=bbox[0] + 4, y=bbox[1] + 4)
        root.update()
        time.sleep(0.05)
    root.update()
    time.sleep(0.2)
    root.update()

    x, y = top.winfo_rootx(), top.winfo_rooty()
    w, h = top.winfo_width(), top.winfo_height()
    full = ImageGrab.grab()
    scale = full.width / root.winfo_screenwidth()
    SHOT.parent.mkdir(parents=True, exist_ok=True)
    full.crop((int(x * scale), int(y * scale), int((x + w) * scale), int((y + h) * scale))).save(SHOT)
    print("shot", SHOT, SHOT.stat().st_size)

    app.scheduler.stop()
    root.destroy()
    return 0


if __name__ == "__main__":
    sys.exit(main())
