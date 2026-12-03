# -*- coding: utf-8 -*-
"""页面体检脚本：打开抖音私信页，打印登录状态、页面结构，便于排查选择器变化。

用法： .venv\\Scripts\\python.exe tools\\probe.py [--visible]
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from spark.config import load_config
from spark.engine import DouyinEngine
from spark.logs import Logger


def main() -> int:
    visible = "--visible" in sys.argv
    cfg = load_config(BASE / "config.json")
    logger = Logger(BASE / "logs")
    eng = DouyinEngine(cfg, logger, BASE)
    try:
        eng.start(headless=not visible)
        eng.page.goto("https://www.douyin.com/chat?isPopup=1", wait_until="domcontentloaded", timeout=60000)
        eng.page.wait_for_timeout(12000)
        print("URL      :", eng.page.url)
        print("TITLE    :", eng.page.title())
        print("LOGGED_IN:", eng.is_logged_in())
        try:
            body = eng.page.locator("body").inner_text(timeout=10000)
        except Exception as exc:
            body = "<读取失败：%s>" % exc
        print("BODY长度 :", len(body))
        print("BODY前600:", body[:600].replace("\n", " | "))
        try:
            html = eng.page.content()
        except Exception as exc:
            html = "<读取失败：%s>" % exc
        print("HTML长度 :", len(html))
        print("HTML前600:", html[:600].replace("\n", " "))
        print("iframe数 :", len(eng.page.frames) - 1)
        print("input数量 :", eng.page.locator("input").count())
        print("可编辑区域:", eng.page.locator('[contenteditable="true"]').count())
        for sel in ('input[placeholder*="搜索"]', 'input[type="search"]', 'input'):
            try:
                print("   %-32s %d" % (sel, eng.page.locator(sel).count()))
            except Exception as exc:
                print("   %-32s 失败 %s" % (sel, exc))
        shot = BASE / "logs" / "screenshots" / ("probe-%s.png" % datetime.now().strftime("%H%M%S"))
        shot.parent.mkdir(parents=True, exist_ok=True)
        eng.page.screenshot(path=str(shot), full_page=False)
        print("截图      :", shot)
    finally:
        eng.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
