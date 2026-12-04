# -*- coding: utf-8 -*-
"""配置加载 / 保存（带默认值合并与原子写入）。"""
from __future__ import annotations

import copy
import json
import os
import tempfile
from pathlib import Path

DEFAULT_CONFIG = {
    "account": {
        "profile": "default",
        "headless": True,          # 发送时后台静默运行，不弹浏览器窗口
        "chat_url": "https://www.douyin.com/chat",
    },
    "schedule": {
        "mode": "window",          # window=时间窗口内随机  fixed=固定时刻  manual=只手动
        "window_start": "08:30",
        "window_end": "23:00",
        "fixed_time": "09:30",
        "max_per_day": 20,
        "min_interval_sec": 6,     # 两位好友之间的随机等待下限（秒），越小越快
        "max_interval_sec": 14,    # 上限（秒）。太短容易被抖音限流，建议不低于 5
        "retry_times": 2,
        "retry_delay_sec": 90,
        "skip_if_sent": True,
    },
    "notify": {
        "login_expired": True,     # 登录失效时：界面红色横幅 + 弹窗 + 提示音
        "popup": True,             # 计划任务/无界面运行时额外弹系统通知（失败回退置顶弹窗）
    },
    "message": {
        "templates": [
            "来啦，今天也续上火花～",
            "打卡续火花，{date}",
            "火花别断呀，都 {days} 天咯",
            "在吗，续个火花",
            "续火花打卡，{emoji}",
        ],
        "append_days": False,
    },
    "engine": {
        "search_wait_ms": 2500,
        "type_delay_ms": 60,
        "send_by_enter": True,
        "login_timeout_sec": 300,
        "slow_mo_ms": 0,
    },
    "friends": [],
}


def _merge(base: dict, incoming: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in (incoming or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def load_config(path: Path) -> dict:
    path = Path(path)
    if not path.exists():
        save_config(path, DEFAULT_CONFIG)
        return copy.deepcopy(DEFAULT_CONFIG)
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        raw = {}
    cfg = _merge(DEFAULT_CONFIG, raw if isinstance(raw, dict) else {})
    return cfg


def save_config(path: Path, cfg: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(cfg, ensure_ascii=False, indent=2)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def hhmm_to_minutes(value: str, default: int = 540) -> int:
    try:
        parts = str(value).strip().split(":")
        return int(parts[0]) * 60 + int(parts[1])
    except Exception:
        return default


def minutes_to_hhmm(minutes: int) -> str:
    minutes = max(0, min(24 * 60 - 1, int(minutes)))
    return "%02d:%02d" % (minutes // 60, minutes % 60)
