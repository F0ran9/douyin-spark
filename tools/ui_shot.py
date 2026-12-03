# -*- coding: utf-8 -*-
"""界面预览截图：用假数据渲染主界面并截图，便于校验排版。"""
from __future__ import annotations

import os
import sys
import tempfile
import time
import tkinter as tk
from pathlib import Path

os.environ["SPARK_NO_SCHEDULER"] = "1"  # 预览截图时绝不触发真实发送

from PIL import ImageGrab

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from spark.config import load_config
from spark.logs import Logger
from spark.state import StateStore
from spark.ui import SparkApp

SHOT = BASE / "logs" / "screenshots" / "ui-preview.png"


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="spark-ui-"))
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
    root.update_idletasks()
    root.update()
    root.lift()
    root.attributes("-topmost", True)
    root.update()
    for i in range(12):
        logger.info("示例日志 %d：正在给「小鱼干」发送消息…" % (i + 1))
        logger.warn("示例日志：页面结构未匹配，重试第 1 次")
    root.update()
    time.sleep(0.4)
    root.update()
    x, y = root.winfo_rootx(), root.winfo_rooty()
    w, h = root.winfo_width(), root.winfo_height()
    print("geometry", x, y, w, h)
    SHOT.parent.mkdir(parents=True, exist_ok=True)
    full = ImageGrab.grab()
    scale = full.width / root.winfo_screenwidth()
    print("screen", full.size, "tk", root.winfo_screenwidth(), "scale", round(scale, 3))
    box = (int(x * scale), int(y * scale), int((x + w) * scale), int((y + h) * scale))
    full.crop(box).save(SHOT)
    print("shot:", SHOT)
    app.scheduler.stop()
    root.destroy()
    return 0


if __name__ == "__main__":
    sys.exit(main())
