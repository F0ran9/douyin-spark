# -*- coding: utf-8 -*-
"""登录后私信页结构探测：把真实 DOM 关键信息落盘，供修选择器使用。

用法（需先关闭软件的浏览器窗口，资料目录不被占用）：
    .venv\\Scripts\\python.exe tools\\dom_login_probe.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = Path(__file__).resolve().parent.parent
PROFILE = BASE / "dist" / "data" / "profile-default"
OUT = BASE / "logs"
SHOT = OUT / "screenshots" / "dom-login.png"

JS_DUMP = r"""
() => {
  const info = (el) => {
    const r = el.getBoundingClientRect();
    return {
      tag: el.tagName.toLowerCase(),
      type: el.getAttribute('type') || '',
      placeholder: el.getAttribute('placeholder') || '',
      aria: el.getAttribute('aria-label') || '',
      role: el.getAttribute('role') || '',
      id: el.id || '',
      cls: (el.className && el.className.toString ? el.className.toString() : '').slice(0, 120),
      x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height),
      visible: !!(r.width && r.height),
      editable: el.isContentEditable === true,
    };
  };
  const inputs = [];
  document.querySelectorAll('input, textarea, [contenteditable="true"], [role="textbox"]').forEach(el => inputs.push(info(el)));

  const searchish = [];
  document.querySelectorAll('*').forEach(el => {
    if (searchish.length >= 25) return;
    const t = (el.childElementCount === 0 ? (el.textContent || '') : '');
    if (t.includes('搜索') || (el.getAttribute('placeholder') || '').includes('搜索')) {
      const r = el.getBoundingClientRect();
      if (r.width && r.height) searchish.push(Object.assign(info(el), {text: t.slice(0, 40)}));
    }
  });

  const bodyKids = [];
  [...document.body.children].forEach(el => bodyKids.push(Object.assign(info(el),
    {html: el.outerHTML.slice(0, 220)})));

  const convTitles = [];
  document.querySelectorAll('div,span,a,li').forEach(el => {
    if (convTitles.length >= 20) return;
    const r = el.getBoundingClientRect();
    if (r.width > 100 && r.height > 20 && r.x < 420 && r.y < 700) {
      const t = (el.textContent || '').trim();
      if (t && t.length < 30 && el.childElementCount <= 2) convTitles.push(Object.assign(info(el), {text: t}));
    }
  });

  return {url: location.href, title: document.title, inputs, searchish, bodyKids, convTitles};
}
"""


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    SHOT.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE),
            channel="chrome",
            headless=True,
            locale="zh-CN",
            viewport={"width": 1440, "height": 900},
            args=["--mute-audio", "--autoplay-policy=user-gesture-required",
                  "--disable-blink-features=AutomationControlled"],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.set_default_timeout(20000)
        page.goto("https://www.douyin.com/chat", wait_until="domcontentloaded")
        time.sleep(12)
        page.screenshot(path=str(SHOT), full_page=False)
        data = page.evaluate(JS_DUMP)
        (OUT / "dom-login.json").write_text(json.dumps(data, ensure_ascii=False, indent=2),
                                            encoding="utf-8")
        print("url:", data["url"])
        print("title:", data["title"])
        print("inputs:", len(data["inputs"]))
        for it in data["inputs"]:
            print("  ", it)
        print("searchish:", len(data["searchish"]))
        for it in data["searchish"]:
            print("  ", it)
        ctx.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
