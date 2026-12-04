# -*- coding: utf-8 -*-
"""登录失效提醒的纯逻辑自检：状态标记 / 区分「过期」与「未登录」/ 清除。"""
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

from spark.notify import login_expired_text
from spark.state import StateStore

tmp = Path(tempfile.mkdtemp(prefix="spark-alert-"))
s = StateStore(tmp / "state.json")

print("ever_sent(empty) =", s.ever_sent())
s.mark_result("u1", "小鱼干", True, "ok")
print("ever_sent(after ok) =", s.ever_sent())

info = s.mark_login_expired("登录态失效，本轮未发送", "测试")
print("marked =", info)
print("read back =", s.login_expired_info())
s.clear_login_expired()
print("after clear =", s.login_expired_info())

t1, b1 = login_expired_text(True, 3)
t2, b2 = login_expired_text(False, 0)
print("TITLE_EXPIRED =", t1)
print("TITLE_FIRST   =", t2)
print("BODY_LEN", len(b1), len(b2))
ok = (info.get("ever_sent") is True and s.login_expired_info() is None
      and t1 != t2 and "3 人" in b1)
print("RESULT", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
