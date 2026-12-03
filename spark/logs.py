# -*- coding: utf-8 -*-
"""日志：按天写入 logs/app-YYYY-MM-DD.log，同时可回调到界面。"""
from __future__ import annotations

import threading
from datetime import datetime
from pathlib import Path


class Logger:
    def __init__(self, log_dir: Path, sink=None, echo: bool = True):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.sink = sink
        self.echo = echo
        self._lock = threading.Lock()

    def _write(self, level: str, msg: str) -> None:
        line = "[%s] %-5s %s" % (datetime.now().strftime("%H:%M:%S"), level, msg)
        with self._lock:
            try:
                fp = self.log_dir / ("app-%s.log" % datetime.now().strftime("%Y-%m-%d"))
                with fp.open("a", encoding="utf-8") as fh:
                    fh.write("[%s] %-5s %s\n" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), level, msg))
            except Exception:
                pass
        if self.sink:
            try:
                self.sink(level, line)
            except Exception:
                pass
        if self.echo:
            print(line, flush=True)

    def info(self, msg: str) -> None:
        self._write("INFO", msg)

    def warn(self, msg: str) -> None:
        self._write("WARN", msg)

    def error(self, msg: str) -> None:
        self._write("ERROR", msg)

    def debug(self, msg: str) -> None:
        self._write("DEBUG", msg)

    def step(self, msg: str) -> None:
        self._write("STEP", msg)
