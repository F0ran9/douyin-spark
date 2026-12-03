# -*- coding: utf-8 -*-
"""摘要查看 dom-login.json 里的会话标题与页面块结构。"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
data = json.loads((BASE / "logs" / "dom-login.json").read_text(encoding="utf-8"))
out = []
out.append("== convTitles ==")
for it in data.get("convTitles", []):
    out.append("  %-30r x=%s y=%s w=%s h=%s cls=%s" % (it.get("text"), it.get("x"), it.get("y"),
                                                         it.get("w"), it.get("h"), it.get("cls", "")[:50]))
out.append("== bodyKids ==")
for it in data.get("bodyKids", []):
    out.append("  %s id=%s cls=%s rect=%s,%s %sx%s" % (it.get("tag"), it.get("id"), it.get("cls", "")[:60],
                                                      it.get("x"), it.get("y"), it.get("w"), it.get("h")))
(BASE / "_dom_sum.txt").write_text("\n".join(out), encoding="utf-8")
print("ok")
