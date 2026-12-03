# -*- coding: utf-8 -*-
"""替换 engine.py 里从 _frame_search_box 到 send_to 的整段实现（按真实 DOM 重写）。"""
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ENG = BASE / "spark" / "engine.py"
NEW = BASE / "_new_engine.txt"

src = ENG.read_text(encoding="utf-8")
block = NEW.read_text(encoding="utf-8")

start = src.index("    def _frame_search_box(self):")
end = src.index("# ---------------------------------------------------------------- 批量执行")
src = src[:start] + block + "\n\n" + src[end:]
ENG.write_text(src, encoding="utf-8")
print("replaced %d chars -> %d chars" % (end - start, len(block)))
