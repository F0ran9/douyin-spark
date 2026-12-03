# -*- coding: utf-8 -*-
"""诊断单个昵称：在不在侧栏、搜索后页面里出现什么。"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
BASE = ROOT / "dist"

from spark.config import load_config
from spark.engine import DouyinEngine, JS_TAG_OPEN_BUTTON
from spark.logs import Logger

NAME = sys.argv[1] if len(sys.argv) > 1 else "小鱼干"
logger = Logger(BASE / "logs")
cfg = load_config(BASE / "config.json")
e = DouyinEngine(cfg, logger, BASE)
try:
    e.start(headless=True)
    e.goto_chat()
    items = e.list_conversations()
    hit = [it for it in items if NAME[:2] in it["name"]]
    print("total:", len(items))
    print("match:", json.dumps(hit, ensure_ascii=False))
    # 侧栏精确查找
    print("sidebar_find:", repr(e.find_conversation(NAME)))
    # 搜索
    e._search(NAME)
    print("after_search conv items:", e.page.locator('[data-e2e="conversation-item"]').count())
    print("sidebar_find2:", repr(e.find_conversation(NAME)))
    print("tag_open:", e.page.evaluate(JS_TAG_OPEN_BUTTON, NAME))
    print("header:", repr(e._header_text()))
    print(e._screenshot("diag-search"))
    # 搜索后页面文字片段
    body = e.page.locator("body").inner_text()[:600]
    print("BODY>>", body.replace("\n", " | "))
finally:
    e.close()
