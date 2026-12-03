# -*- coding: utf-8 -*-
"""验证「从抖音导入会话」弹窗：勾选 2 行 → 添加 → 名单落库，并截图。"""
from __future__ import annotations

import json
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

SHOT = BASE / "logs" / "screenshots" / "import-dialog.png"

ui.messagebox.showinfo = lambda *a, **k: None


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
    items = json.loads((BASE / "logs" / "import-test.json").read_text(encoding="utf-8"))
    tmp = Path(tempfile.mkdtemp(prefix="spark-imp-"))
    cfg = load_config(BASE / "config.json")
    cfg["friends"] = []
    store = StateStore(tmp / "state.json")
    logger = Logger(tmp / "logs", echo=False)
    root = tk.Tk()
    app = ui.SparkApp(root, BASE, cfg, store, logger)
    root.update()

    app._show_import_dialog(items)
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
    for i, r in enumerate(rows):
        bbox = tree.bbox(r, "pick")
        if not bbox:
            print("no bbox for", r)
            continue
        tree.event_generate("<Button-1>", x=bbox[0] + 4, y=bbox[1] + 4)
        root.update()
        time.sleep(0.05)
    print("picked_rows", [tree.set(r, "pick") for r in rows])

    btn = find_button(top, "添加选中")
    print("add_button_text", btn.cget("text") if btn else None)

    root.update()
    time.sleep(0.2)
    root.update()
    x, y = top.winfo_rootx(), top.winfo_rooty()
    w, h = top.winfo_width(), top.winfo_height()
    full = ImageGrab.grab()
    scale = full.width / root.winfo_screenwidth()
    SHOT.parent.mkdir(parents=True, exist_ok=True)
    full.crop((int(x * scale), int(y * scale), int((x + w) * scale), int((y + h) * scale))).save(SHOT)
    print("shot", SHOT)

    if btn:
        btn.invoke()
        root.update()
    print("friends_after", [f["name"] for f in cfg["friends"]])
    print("tree_rows", len(app.tree.get_children()))

    app.scheduler.stop()
    root.destroy()
    ok = len(cfg["friends"]) == 2 and len(app.tree.get_children()) == 0
    return 0 if cfg["friends"] else 1


if __name__ == "__main__":
    sys.exit(main())
