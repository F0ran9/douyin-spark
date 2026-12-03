# -*- coding: utf-8 -*-
"""只输入不发送：确认 contenteditable 能正确填字、发送按钮可点，然后清空退出。"""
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


def first_lines(engine):
    return engine.page.evaluate(
        """() => [...document.querySelectorAll('[data-e2e="conversation-item"]')]
                 .slice(0, 6)
                 .map(it => { const t = it.querySelector('[class*="ConversationItemtitle"]');
                              return t ? String(t.innerText || '').split('\\n')[0].trim() : ''; })
                 .filter(Boolean)"""
    )


def main() -> int:
    cfg = load_config(DIST / "config.json")
    log = Logger(DIST / "logs", echo=False)
    engine = DouyinEngine(cfg, log, DIST)
    report = {}
    try:
        engine.start(headless=True)
        engine.goto_chat()
        report["ready"] = engine.wait_chat_ready(25)
        report["names"] = first_lines(engine)
        if not report["names"]:
            print("no conversations loaded")
            return 1
        target = report["names"][0]
        report["target"] = target
        report["matched"] = engine.find_conversation(target)
        report["opened"] = engine._open_by_sidebar(target)
        report["header"] = engine._header_text()

        inp = engine._chat_input()
        report["chat_input"] = inp is not None
        if inp is not None:
            inp.click()
            engine._sleep(0.2, 0.4)
            test_text = "测试输入（不会发送）"
            inp.fill(test_text)
            engine._sleep(0.4, 0.7)
            typed = (inp.inner_text() or "").strip()
            report["typed"] = typed
            report["typed_ok"] = test_text in typed
            report["send_button"] = engine.page.evaluate(
                """() => {
                    const cands = [...document.querySelectorAll('button,[role=button],div,span')];
                    for (const el of cands) {
                        const t = (el.innerText || '').trim();
                        if (t !== '发送') continue;
                        const r = el.getBoundingClientRect();
                        if (!r.width || !r.height) continue;
                        return {found: true, x: Math.round(r.x), y: Math.round(r.y)};
                    }
                    return {found: false};
                }"""
            )
            # 清空，绝不发送
            engine.page.keyboard.press("Control+a")
            engine._sleep(0.2, 0.4)
            engine.page.keyboard.press("Backspace")
            engine._sleep(0.3, 0.6)
            report["after_clear"] = (inp.inner_text() or "").strip()
            engine._screenshot("verify-compose")
    finally:
        engine.close()
    (BASE / "logs" / "verify-compose.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False)[:1000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
