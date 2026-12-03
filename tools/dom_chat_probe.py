# -*- coding: utf-8 -*-
"""探测会话列表项内部结构与「点开会话后的输入区」，用于重写选择器（只看不发）。"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent.parent
PROFILE = BASE / "dist" / "data" / "profile-default"
OUT = BASE / "logs"
SHOT1 = OUT / "screenshots" / "chat-list.png"
SHOT2 = OUT / "screenshots" / "chat-open.png"

JS_LIST = r"""
() => {
  const items = [...document.querySelectorAll('[class*="ConversationItemwrapper"]')].slice(0, 3);
  const dump = (el) => {
    const r = el.getBoundingClientRect();
    return {
      cls: (el.className || '').toString(),
      rect: [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)],
      html: el.outerHTML.slice(0, 1200),
      kids: [...el.children].map(c => ({cls: (c.className || '').toString(), text: (c.innerText || '').slice(0, 40)})),
      texts: [...el.querySelectorAll('*')].filter(e => e.childElementCount === 0 && (e.innerText || '').trim())
        .slice(0, 8).map(e => ({cls: (e.className || '').toString().slice(0, 60), text: (e.innerText || '').trim().slice(0, 30)})),
    };
  };
  return {count: items.length, items: items.map(dump)};
}
"""

JS_OPENED = r"""
() => {
  const info = (el) => {
    const r = el.getBoundingClientRect();
    return {
      tag: el.tagName.toLowerCase(), type: el.getAttribute('type') || '',
      ph: el.getAttribute('placeholder') || '', role: el.getAttribute('role') || '',
      cls: (el.className || '').toString().slice(0, 90),
      rect: [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)],
      editable: el.isContentEditable === true,
    };
  };
  const editables = [];
  document.querySelectorAll('textarea, input, [contenteditable="true"], [role="textbox"]').forEach(e => editables.push(info(e)));
  const buttons = [];
  document.querySelectorAll('button, [role="button"], div, span').forEach(e => {
    if (buttons.length >= 15) return;
    const t = (e.innerText || '').trim();
    if (!t || t.length > 4) return;
    if (['发送', '表情', '图片', '语音', '视频', '通话'].includes(t)) {
      const r = e.getBoundingClientRect();
      if (r.width && r.height) buttons.push(Object.assign(info(e), {text: t}));
    }
  });
  const header = [];
  document.querySelectorAll('[class*="title"], [class*="Title"]').forEach(e => {
    if (header.length >= 10) return;
    const r = e.getBoundingClientRect();
    const t = (e.innerText || '').trim();
    if (r.x > 300 && t && t.length < 40) header.push({cls: (e.className || '').toString().slice(0, 60), text: t, rect: [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)]});
  });
  return {editables, buttons, header};
}
"""


def main() -> int:
    SHOT1.parent.mkdir(parents=True, exist_ok=True)
    result = {}
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE), channel="chrome", headless=True, locale="zh-CN",
            viewport={"width": 1440, "height": 900},
            args=["--mute-audio", "--autoplay-policy=user-gesture-required",
                  "--disable-blink-features=AutomationControlled"],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.set_default_timeout(20000)
        page.goto("https://www.douyin.com/chat", wait_until="domcontentloaded")
        # 等搜索框出现（登录后界面就绪标志）
        for _ in range(30):
            if page.locator('input[placeholder*="搜索"]').count():
                break
            time.sleep(1)
        time.sleep(3)
        page.screenshot(path=str(SHOT1))
        result["list"] = page.evaluate(JS_LIST)

        # 点开第一个会话（只点开，不发消息）
        first = page.locator('[class*="ConversationItemwrapper"]').first
        if first.count():
            first.click()
            time.sleep(5)
        page.screenshot(path=str(SHOT2))
        result["opened"] = page.evaluate(JS_OPENED)

        (OUT / "dom-chat.json").write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                           encoding="utf-8")
        print("list count:", result["list"].get("count"))
        print("editables:", json.dumps(result["opened"]["editables"], ensure_ascii=False)[:600])
        print("buttons:", json.dumps(result["opened"]["buttons"], ensure_ascii=False)[:400])
        print("header:", json.dumps(result["opened"]["header"], ensure_ascii=False)[:400])
        ctx.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
