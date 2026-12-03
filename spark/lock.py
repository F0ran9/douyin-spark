# -*- coding: utf-8 -*-
"""浏览器资料独占锁：防止软件与计划任务同时占用同一个 Chrome 资料目录。"""
from __future__ import annotations

import time
from pathlib import Path

try:
    import msvcrt
except ImportError:  # pragma: no cover - 非 Windows 环境退化为无锁
    msvcrt = None


class ProfileLock:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._fh = None

    def acquire(self, wait_sec: int = 20) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = open(self.path, "a+", encoding="utf-8")
        if msvcrt is None:
            return True
        try:
            if self._fh.tell() == 0:
                self._fh.write("lock")
                self._fh.flush()
            self._fh.seek(0)
        except Exception:
            pass
        deadline = time.time() + wait_sec
        while True:
            try:
                msvcrt.locking(self._fh.fileno(), msvcrt.LK_NBLCK, 1)
                return True
            except OSError:
                if time.time() >= deadline:
                    return False
                time.sleep(1)

    def release(self) -> None:
        if self._fh is None:
            return
        try:
            if msvcrt is not None:
                self._fh.seek(0)
                msvcrt.locking(self._fh.fileno(), msvcrt.LK_UNLCK, 1)
        except Exception:
            pass
        try:
            self._fh.close()
        except Exception:
            pass
        self._fh = None
