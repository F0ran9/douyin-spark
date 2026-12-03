# -*- coding: utf-8 -*-
"""内置调度器：每日在设定的窗口内随机选一个时间点执行一轮。"""
from __future__ import annotations

import random
import threading
from datetime import date, datetime, time, timedelta

from .config import hhmm_to_minutes, minutes_to_hhmm


class Scheduler(threading.Thread):
    def __init__(self, get_cfg, store, on_due, logger):
        super().__init__(daemon=True)
        self.get_cfg = get_cfg
        self.store = store
        self.on_due = on_due
        self.logger = logger
        self._stop_event = threading.Event()

    def stop(self) -> None:
        self._stop_event.set()

    # ---------------- 计划时间 ----------------
    def _planned_time(self) -> datetime | None:
        cfg = self.get_cfg()
        sched = cfg["schedule"]
        mode = str(sched.get("mode", "window"))
        if mode == "manual":
            return None

        today = date.today()
        today_key = today.isoformat()
        run = self.store.run_info(today_key)
        if run.get("planned"):
            try:
                hour, minute = run["planned"].split(":")[:2]
                return datetime.combine(today, time(int(hour), int(minute)))
            except Exception:
                pass

        now_min = datetime.now().hour * 60 + datetime.now().minute
        if mode == "fixed":
            mins = hhmm_to_minutes(sched.get("fixed_time", "09:30"), 570)
            if now_min > mins:
                return None  # 固定时刻已过，今天不再补发（避免一开程序就突然群发）
        else:
            start = hhmm_to_minutes(sched.get("window_start", "08:30"), 510)
            end = hhmm_to_minutes(sched.get("window_end", "23:00"), 1380)
            if end <= start:
                end = start + 60
            if now_min >= end:
                return None
            # 只在“现在之后”随机，避免一启动就判定为已到点而立刻群发
            lo = max(start, now_min + 3)
            if lo >= end:
                return None
            mins = random.Random("%s-%d" % (today_key, now_min)).randint(lo, end)
        planned = minutes_to_hhmm(mins)
        self.store.touch_run(planned=planned)
        self.logger.info("今日计划发送时间：%s（%s）" % (planned, "窗口内随机" if mode == "window" else "固定时刻"))
        return datetime.combine(today, time(mins // 60, mins % 60))

    # ---------------- 主循环 ----------------
    def run(self) -> None:
        self.logger.info("调度器已启动（模式：%s）" % self.get_cfg()["schedule"].get("mode"))
        while not self._stop_event.is_set():
            try:
                planned = self._planned_time()
                if planned is not None:
                    run = self.store.run_info()
                    status = str(run.get("status") or "")
                    attempts = int(run.get("auto_attempts", 0))
                    if datetime.now() >= planned and status not in ("done", "running") and attempts < 2:
                        self.logger.step("到达计划时间 %s，开始执行本轮续火花" % planned.strftime("%H:%M"))
                        self.store.touch_run(status="running", auto_attempts=attempts + 1)
                        try:
                            self.on_due(planned)
                        except Exception as exc:
                            self.logger.error("触发执行失败：%s" % exc)
                            self.store.touch_run(status="failed")
            except Exception as exc:
                self.logger.error("调度器异常：%s" % exc)
            self._stop_event.wait(20)
        self.logger.info("调度器已停止")
