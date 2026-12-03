# -*- coding: utf-8 -*-
"""摘要 dom-chat.json：会话项内部结构 + 打开后的输入区。"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
data = json.loads((BASE / "logs" / "dom-chat.json").read_text(encoding="utf-8"))
out = []
for i, item in enumerate(data["list"]["items"]):
    out.append("ITEM %d cls=%s rect=%s" % (i, item["cls"], item["rect"]))
    out.append("  kids:")
    for k in item["kids"]:
        out.append("    %-50s | %r" % (k["cls"][:50], k["text"][:40]))
    out.append("  leaf texts:")
    for t in item["texts"]:
        out.append("    %-40s | %r" % (t["cls"][:40], t["text"]))
    out.append("  html head: %s" % item["html"][:400].replace("\n", " "))
    out.append("")
out.append("OPENED editables: %s" % json.dumps(data["opened"]["editables"], ensure_ascii=False)[:400])
(BASE / "_dc_sum.txt").write_text("\n".join(out), encoding="utf-8")
print("ok")
