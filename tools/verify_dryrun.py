# -*- coding: utf-8 -*-
"""试运行整条发送链路（不发送）：定位会话 → 填入模板文案 → 清空。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from spark.config import load_config
from spark.engine import DouyinEngine
from spark.logs import Logger
from spark.message import render_message

DIST = BASE / "dist"


def main() -> int:
    cfg = load_config(DIST / "config.json")
    log = Logger(DIST / "logs", echo=False)
    engine = DouyinEngine(cfg, log, DIST)
    report = {"ok": False}
    try:
        engine.start(headless=True)
        engine.goto_chat()
        report["ready"] = engine.wait_chat_ready(25)
        names = engine.page.evaluate(
            """() => [...document.querySelectorAll('[data-e2e="conversation-item"]')].slice(0,3)
                     .map(it => { const t = it.querySelector('[class*="ConversationItemtitle"]');
                                  return t ? String(t.innerText||'').split('\\n')[0].trim() : ''; })
                     .filter(Boolean)"""
        )
        report["names"] = names
        target = names[1] if len(names) > 1 else names[0]
        report["target"] = target
        text = render_message(cfg["message"].get("templates"), days=0,
                              append_days=bool(cfg["message"].get("append_days")))
        report["text"] = text
        engine.send_to(target, text, dry=True)
        inp = engine._chat_input()
        report["input_after"] = engine._norm(inp.inner_text()) if inp else "?"
        report["ok"] = report["input_after"] == ""
        engine._screenshot("dry-run")
    finally:
        engine.close()
    (BASE / "logs" / "verify-dryrun.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
