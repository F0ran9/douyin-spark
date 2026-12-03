# -*- coding: utf-8 -*-
"""未登录场景下的端到端自检：应当快速判定「需要登录」，不会真的发送任何消息。

用法： .venv\\Scripts\\python.exe tools\\selftest_runonce.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from spark.config import load_config
from spark.engine import run_batch
from spark.logs import Logger
from spark.state import StateStore


def main() -> int:
    cfg = load_config(BASE / "config.json")
    cfg = dict(cfg)
    cfg["friends"] = [{"id": "selftest001", "name": "自检用-不存在的账号", "note": "自检", "enabled": True}]
    tmp = Path(tempfile.mkdtemp(prefix="spark-selftest-"))
    store = StateStore(tmp / "state.json")
    logger = Logger(tmp / "logs")
    summary = run_batch(BASE, cfg, store, logger, headless=True)
    print("登录所需:", summary["login_required"])
    print("结构异常:", summary.get("structure_error"))
    print("成功/失败:", len(summary["sent"]), len(summary["failed"]))
    ok = summary["login_required"] and not summary["sent"]
    print("SELFTEST", "OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
