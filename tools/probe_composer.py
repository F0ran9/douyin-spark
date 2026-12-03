# -*- coding: utf-8 -*-
"""探测聊天输入区右侧的发送按钮真实形态（只输入不发送，最后清空）。"""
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

JS_DUMP = """
() => {
  const out = {buttons: [], sendish: [], composer: null};
  const vis = (el) => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  for (const el of [...document.querySelectorAll('button, [role="button"], svg, i, span, div')]) {
    if (!vis(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.y < 700) continue;
    const txt = (el.innerText || '').trim();
    const tag = el.tagName.toLowerCase();
    const cls = String(el.className || '').slice(0, 90);
    const aria = el.getAttribute('aria-label') || '';
    const rec = {tag, cls, aria, txt: txt.slice(0, 20),
                 x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width)};
    if (tag === 'button' || el.getAttribute('role') === 'button') out.buttons.push(rec);
    if (aria.includes('发送') || cls.toLowerCase().includes('send') || txt.includes('发送')) {
      out.sendish.push(rec);
    }
  }
  const ed = document.querySelector('[class*="messageEditorinputArea"]');
  if (ed) {
    let p = ed.parentElement;
    for (let i = 0; i < 3 && p; i++) p = p.parentElement;
    out.composer = p ? p.innerText.slice(0, 120) : null;
  }
  return out;
}
"""


def main() -> int:
    cfg = load_config(DIST / "config.json")
    log = Logger(DIST / "logs", echo=False)
    engine = DouyinEngine(cfg, log, DIST)
    report = {}
    try:
        engine.start(headless=True)
        engine.goto_chat()
        engine.wait_chat_ready(25)
        names = engine.page.evaluate(
            """() => [...document.querySelectorAll('[data-e2e="conversation-item"]')].slice(0,1)
                     .map(it => { const t = it.querySelector('[class*="ConversationItemtitle"]');
                                  return t ? String(t.innerText||'').split('\\n')[0].trim() : ''; })"""
        )
        target = names[0]
        report["target"] = target
        report["opened"] = engine._open_by_sidebar(target)
        inp = engine._chat_input()
        inp.click()
        inp.fill("测试")
        engine._sleep(0.5, 1.0)
        report["dump"] = engine.page.evaluate(JS_DUMP)
        report["active"] = engine.page.evaluate(
            "() => { const a = document.activeElement; return a ? a.tagName + '.' + "
            "String(a.className || '').slice(0,60) : 'none'; }")
        engine.page.keyboard.press("Control+a")
        engine._sleep(0.2, 0.3)
        engine.page.keyboard.press("Backspace")
        engine._sleep(0.3, 0.5)
        engine._screenshot("probe-composer")
    finally:
        engine.close()
    (BASE / "logs" / "probe-composer.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report["dump"], ensure_ascii=False)[:1500])
    return 0


if __name__ == "__main__":
    sys.exit(main())
