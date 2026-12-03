# -*- coding: utf-8 -*-
"""校验 bat 的 GBK 编码与内容（输出 UTF-8，便于查看）。"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
out = []

for p in [BASE / "dist" / "设置每天定时.bat", BASE / "dist" / "取消每天定时.bat"]:
    raw = p.read_bytes()
    try:
        text = raw.decode("gbk")
        ok = True
    except UnicodeDecodeError as exc:
        text = str(exc)
        ok = False
    out.append("FILE=%s GBK_OK=%s BYTES=%d" % (p.name, ok, len(raw)))
    out.append(text)
    out.append("---")

path = BASE / "_bat3.txt"
path.write_text("\n".join(out), encoding="utf-8")
print("ok")
