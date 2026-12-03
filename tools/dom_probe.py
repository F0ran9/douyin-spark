# -*- coding: utf-8 -*-
"""DOM 探测：从私信页 HTML 里提取 placeholder、可编辑区域、含「聊天/搜索」的节点特征。

用法： .venv\\Scripts\\python.exe tools\\dom_probe.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from spark.config import load_config
from spark.engine import DouyinEngine
from spark.logs import Logger


def main() -> int:
    cfg = load_config(BASE / "config.json")
    logger = Logger(BASE / "logs")
    eng = DouyinEngine(cfg, logger, BASE)
    try:
        eng.start(headless=True)
        eng.goto_chat()
        html = eng.page.content()
        print("HTML 长度:", len(html))

        phs = sorted(set(re.findall(r'placeholder="([^"]{1,40})"', html)))
        print("placeholder 列表:", phs)

        for kw in ("搜索", "聊天", "发消息", "私信"):
            hits = [m.start() for m in re.finditer(kw, html)]
            print("%s 出现 %d 次" % (kw, len(hits)))
            for pos in hits[:3]:
                print("   ...", html[max(0, pos - 90):pos + 60].replace("\n", " "))

        eds = sorted(set(re.findall(r'contenteditable="(true|false)"', html)))
        print("contenteditable 值:", eds)
        print("输入框数量:", eng.page.locator("input").count(),
              "可编辑:", eng.page.locator('[contenteditable="true"]').count())
        print("dom登录判定:", eng._dom_logged_in(), "cookie判定:", eng._cookie_logged_in())
    finally:
        eng.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
