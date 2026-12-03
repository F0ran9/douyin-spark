# -*- coding: utf-8 -*-
"""探一下：滚动会话列表后火花天数是否补全（只读）。"""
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

JS_SCROLL = """
() => {
  let box = null;
  for (const el of document.querySelectorAll('div')) {
    const st = getComputedStyle(el);
    if ((st.overflowY === 'auto' || st.overflowY === 'scroll') && el.scrollHeight > el.clientHeight + 20) {
      if (el.querySelector('[data-e2e="conversation-item"]')) { box = el; break; }
    }
  }
  if (!box) return {scrolled: false};
  const out = {scrolled: true, height: box.scrollHeight, client: box.clientHeight};
  box.scrollTop = box.scrollHeight;
  return out;
}
"""


def read(engine):
    items = engine.list_conversations()
    n_streak = sum(1 for it in items if it["streak"])
    return len(items), n_streak, items


def main() -> int:
    cfg = load_config(DIST / "config.json")
    log = Logger(DIST / "logs", echo=False)
    engine = DouyinEngine(cfg, log, DIST)
    try:
        engine.start(headless=True)
        engine.goto_chat()
        engine.wait_chat_ready(25)
        before = read(engine)
        print("before count=%d streak=%d" % before[:2])
        info = engine.page.evaluate(JS_SCROLL)
        print("scroll", info)
        engine.page.wait_for_timeout(1500)
        after = read(engine)
        print("after count=%d streak=%d" % after[:2])
        for it in after[2]:
            print(json.dumps(it, ensure_ascii=False))
    finally:
        engine.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
