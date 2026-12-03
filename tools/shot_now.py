# -*- coding: utf-8 -*-
"""整屏截图（用于确认发送时不会弹浏览器窗口）。"""
import sys
from pathlib import Path

from PIL import ImageGrab

out = Path(sys.argv[1])
ImageGrab.grab().save(out)
print("saved", out)
