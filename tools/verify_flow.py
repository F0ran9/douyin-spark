# -*- coding: utf-8 -*-
"""链路验证（不发送）：自检 → 侧栏按昵称找到会话 → 点开 → 确认聊天输入框。"""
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
    report = {}
    try:
        engine.start(headless=True)
        engine.goto_chat()
        report["logged_in"] = engine.is_logged_in()
        check = engine.selfcheck()
        report["selfcheck"] = check
        names = engine.page.evaluate(
            """() => [...document.querySelectorAll('[data-e2e="conversation-item"]')]
                     .slice(0, 8)
                     .map(it => { const t = it.querySelector('[class*="ConversationItemtitle"]');
                                  return t ? (t.innerText || '').trim() : ''; })
                     .filter(Boolean)"""
        )
        report["sidebar_names"] = names
        if names:
            target = names[0]
            report["target"] = target
            report["matched_title"] = engine.find_conversation(target)
            report["opened"] = engine._open_by_sidebar(target)
            inp = engine._chat_input()
            report["chat_input_found"] = inp is not None
            report["header"] = engine._header_text()
        engine._screenshot("verify-flow")
    finally:
        engine.close()
    (BASE / "logs" / "verify-flow.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                                    encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False)[:1200])
    return 0


if __name__ == "__main__":
    sys.exit(main())
