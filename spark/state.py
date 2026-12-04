# -*- coding: utf-8 -*-
"""运行状态与好友发送记录持久化（data/state.json）。"""
from __future__ import annotations

import json
import os
import tempfile
import threading
import uuid
from datetime import date, timedelta
from pathlib import Path

_HISTORY_LIMIT = 400


def new_state() -> dict:
    return {"friends": {}, "runs": {}, "history": []}


def load_state(path: Path) -> dict:
    path = Path(path)
    if not path.exists():
        return new_state()
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return new_state()
    if not isinstance(data, dict):
        return new_state()
    data.setdefault("friends", {})
    data.setdefault("runs", {})
    data.setdefault("history", [])
    return data


def save_state(path: Path, state: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(state, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


class StateStore:
    """线程安全的状态容器。"""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.state = load_state(self.path)
        self._lock = threading.RLock()

    def save(self) -> None:
        with self._lock:
            save_state(self.path, self.state)

    def friend_state(self, fid: str) -> dict:
        with self._lock:
            return self.state["friends"].setdefault(fid, {})

    def sent_today(self, fid: str, today: str | None = None) -> bool:
        today = today or date.today().isoformat()
        with self._lock:
            return self.friend_state(fid).get("last_sent_date") == today

    def sent_count_today(self, today: str | None = None) -> int:
        today = today or date.today().isoformat()
        with self._lock:
            run = self.state["runs"].get(today) or {}
            return int(run.get("sent", 0))

    def mark_result(self, fid: str, name: str, ok: bool, detail: str = "") -> None:
        from datetime import datetime
        today = date.today().isoformat()
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        with self._lock:
            rec = self.state["friends"].setdefault(fid, {})
            rec["name"] = name
            if ok and rec.get("last_sent_date") != today:
                rec["days"] = int(rec.get("days", 0)) + 1 if rec.get("last_sent_date") == yesterday else 1
                rec["last_sent_date"] = today
                rec["fail_count"] = 0
            elif not ok:
                rec["fail_count"] = int(rec.get("fail_count", 0)) + 1
            run = self.state["runs"].setdefault(today, {})
            key = "sent" if ok else "failed"
            run[key] = int(run.get(key, 0)) + 1
            self.state["history"].append({
                "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "name": name,
                "ok": ok,
                "detail": (detail or "")[:200],
            })
            if len(self.state["history"]) > _HISTORY_LIMIT:
                self.state["history"] = self.state["history"][-_HISTORY_LIMIT:]
            self.save()

    def touch_run(self, **kwargs) -> dict:
        today = date.today().isoformat()
        with self._lock:
            run = self.state["runs"].setdefault(today, {})
            run.update({k: v for k, v in kwargs.items() if v is not None})
            self.save()
            return dict(run)

    def run_info(self, day: str | None = None) -> dict:
        day = day or date.today().isoformat()
        with self._lock:
            return dict(self.state["runs"].get(day) or {})

    # ---------------- 登录失效提醒 ----------------
    def ever_sent(self) -> bool:
        """历史上有没有成功发送过（用来区分「登录过期」和「从未登录」）。"""
        with self._lock:
            for rec in (self.state.get("history") or []):
                if rec.get("ok"):
                    return True
            for run in (self.state.get("runs") or {}).values():
                if int((run or {}).get("sent", 0)) > 0:
                    return True
            return False

    def mark_login_expired(self, reason: str = "", source: str = "") -> dict:
        from datetime import datetime
        info = {
            "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "reason": (reason or "")[:200],
            "source": source or "",
            "ever_sent": self.ever_sent(),
        }
        with self._lock:
            self.state["login_alert"] = info
            self.save()
        return dict(info)

    def login_expired_info(self) -> dict | None:
        with self._lock:
            info = self.state.get("login_alert")
            return dict(info) if isinstance(info, dict) else None

    def clear_login_expired(self) -> None:
        with self._lock:
            if self.state.pop("login_alert", None) is not None:
                self.save()


def ensure_friend_ids(friends: list) -> list:
    for f in friends:
        if not f.get("id"):
            f["id"] = uuid.uuid4().hex[:10]
        f.setdefault("enabled", True)
        f.setdefault("note", "")
    return friends
