# -*- coding: utf-8 -*-
"""登录失效横幅的界面自检：造一个「上次执行登录失效」的状态，启动界面截图。"""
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

SHOT = BASE / "logs" / "screenshots" / "ui-login-alert.png"


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="spark-alert-ui-"))
    cfg = load_config(BASE / "config.json")
    cfg["friends"] = [
        {"id": "u1", "name": "小鱼干", "note": "大学同学", "enabled": True},
        {"id": "u2", "name": "阿哲", "note": "打球", "enabled": True},
    ]
    (cfg.setdefault("notify", {}))["login_expired"] = True
    store = StateStore(tmp / "state.json")
    store.mark_result("u1", "小鱼干", True, "ok")
    store.mark_login_expired("登录态失效，本轮未发送", "定时执行")
    logger = Logger(tmp / "logs", echo=False)

    root = tk.Tk()
    app = SparkApp(root, BASE, cfg, store, logger)
    root.update_idletasks()
    root.update()
    root.lift()
    root.attributes("-topmost", True)
    for _ in range(10):
        root.update()
        time.sleep(0.12)
    logger.error("本轮因登录态失效未执行，请点击「登录 / 检测登录」重新扫码")
    root.update()
    time.sleep(0.3)
    root.update()

    x, y = root.winfo_rootx(), root.winfo_rooty()
    w, h = root.winfo_width(), root.winfo_height()
    print("geometry", x, y, w, h)
    print("banner_mapped", app.banner.winfo_ismapped())
    print("banner_text", app.banner_text.cget("text"))
    mapped = bool(app.banner.winfo_ismapped())
    SHOT.parent.mkdir(parents=True, exist_ok=True)
    full = ImageGrab.grab()
    scale = full.width / root.winfo_screenwidth()
    box = (int(x * scale), int(y * scale), int((x + w) * scale), int((y + h) * scale))
    full.crop(box).save(SHOT)
    print("shot:", SHOT)
    root.destroy()
    return 0 if mapped else 1


if __name__ == "__main__":
    sys.exit(main())
