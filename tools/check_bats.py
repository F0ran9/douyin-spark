# -*- coding: utf-8 -*-
"""校验批处理文件为 GBK 编码且可正常解码。"""
from __future__ import annotations

import glob
import pathlib


def main() -> None:
    for p in sorted(glob.glob("*.bat")):
        text = pathlib.Path(p).read_text(encoding="gbk")
        print(p, len(pathlib.Path(p).read_bytes()), "|", text.splitlines()[1])


if __name__ == "__main__":
    main()
