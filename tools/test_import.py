# -*- coding: utf-8 -*-
"""验证 list_conversations：用已登录资料读会话列表（不发送任何消息）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from spark.config import load_config
from spark.engine import DouyinEngine
from spark.logs import Logger

DIST = BASE / "dist"


def main() -> int:
    cfg = load_config(DIST / "config.json")
    log = Logger(DIST / "logs", echo=False)
    engine = DouyinEngine(cfg, log, DIST)
    try:
        engine.start(headless=True)
        engine.goto_chat()
        if not engine.is_logged_in():
            print("NOT_LOGGED_IN")
            return 2
        ok = engine.wait_chat_ready(25)
        items = engine.list_conversations() if ok else []
        print("ready", ok, "count", len(items))
        for it in items:
            print(json.dumps(it, ensure_ascii=False))
        (BASE / "logs" / "import-test.json").write_text(
            json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    finally:
        engine.close()
    return 0 if items else 1


if __name__ == "__main__":
    sys.exit(main())
