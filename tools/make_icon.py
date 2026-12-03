# -*- coding: utf-8 -*-
"""把生成的 PNG 转成多尺寸 app.ico（Windows 应用图标）。"""
from __future__ import annotations

from pathlib import Path

from PIL import Image

BASE = Path(__file__).resolve().parent.parent
SRC = BASE / "build_tmp" / "icon_raw.png"
DST = BASE / "app.ico"

SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def main() -> None:
    img = Image.open(SRC).convert("RGBA")
    side = min(img.width, img.height)
    left = (img.width - side) // 2
    top = (img.height - side) // 2
    img = img.crop((left, top, left + side, top + side))
    img = img.resize((256, 256), Image.LANCZOS)
    img.save(DST, format="ICO", sizes=SIZES)
    print("icon:", DST, DST.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
