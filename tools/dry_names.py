# -*- coding: utf-8 -*-
"""按顺序打开多个会话（含群聊），验证不会串会话。用法：
    python tools/dry_names.py "小鱼干" "阿智" "老王的群聊"
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
BASE = ROOT / "dist"            # 用 dist 里已登录的浏览器资料

from spark.config import load_config
from spark.engine import DouyinEngine
from spark.logs import Logger

names = [a for a in sys.argv[1:] if a.strip()]
logger = Logger(BASE / "logs")
cfg = load_config(BASE / "config.json")
engine = DouyinEngine(cfg, logger, BASE)
ok = 0
try:
    engine.start(headless=True)
    engine.goto_chat()
    print("logged_in:", engine.is_logged_in())
    for name in names:
        try:
            engine.open_conversation(name)
            print("OPEN_OK  %-22s header=%r" % (name, engine._header_text()))
            ok += 1
        except Exception as exc:
            print("OPEN_ERR %-22s %s" % (name, exc))
finally:
    engine.close()
print("done: %d/%d" % (ok, len(names)))
sys.exit(0 if ok == len(names) else 1)
