# -*- coding: utf-8 -*-
"""连续给多个好友「试运行」发一条文案（只填字不发送），验证切换会话后输入框仍可用。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
BASE = ROOT / "dist"

from spark.config import load_config
from spark.engine import DouyinEngine
from spark.logs import Logger

names = [a for a in sys.argv[1:] if a.strip()]
logger = Logger(BASE / "logs")
cfg = load_config(BASE / "config.json")
e = DouyinEngine(cfg, logger, BASE)
ok = 0
try:
    e.start(headless=True)
    e.goto_chat()
    for name in names:
        try:
            e.send_to(name, "试运行文案", dry=True)
            print("DRY_OK  %-20s header=%r" % (name, e._header_text()))
            ok += 1
        except Exception as exc:
            print("DRY_ERR %-20s %s" % (name, exc))
finally:
    e.close()
print("done: %d/%d" % (ok, len(names)))
sys.exit(0 if ok == len(names) else 1)
