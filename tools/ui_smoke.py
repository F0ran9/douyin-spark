# -*- coding: utf-8 -*-
"""界面自检：在隐藏窗口下构建全部控件，验证界面代码可用。"""
from __future__ import annotations

import sys
import tempfile
import tkinter as tk
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from spark.config import load_config
from spark.logs import Logger
from spark.state import StateStore
from spark.ui import SparkApp


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="spark-ui-"))
    cfg = load_config(BASE / "config.json")
    cfg["friends"] = [
        {"id": "uismoke1", "name": "测试好友A", "note": "自检", "enabled": True},
        {"id": "uismoke2", "name": "测试好友B", "note": "", "enabled": False},
    ]
    store = StateStore(tmp / "state.json")
    logger = Logger(tmp / "logs", echo=False)
    root = tk.Tk()
    root.withdraw()
    app = SparkApp(root, BASE, cfg, store, logger)
    root.update_idletasks()
    root.update()
    print("UI_OK rows=", len(app.tree.get_children()))
    print("UI_OK mode=", app.var_mode.get(), "templates=", len(cfg["message"]["templates"]))
    app.scheduler.stop()
    root.destroy()
    return 0


if __name__ == "__main__":
    sys.exit(main())
