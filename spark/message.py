# -*- coding: utf-8 -*-
"""文案渲染：模板变量、随机表情、连续天数附加。"""
from __future__ import annotations

import random
from datetime import date

EMOJIS = ["🔥", "✨", "🌙", "☀️", "🍀", "💫"]


def render_message(templates, days: int = 0, append_days: bool = False, rng: random.Random | None = None) -> str:
    rng = rng or random.Random()
    templates = [t for t in (templates or []) if str(t).strip()]
    if not templates:
        templates = ["来啦，续个火花～"]
    text = str(rng.choice(templates))
    text = text.replace("{date}", "%d月%d日" % (date.today().month, date.today().day))
    text = text.replace("{days}", str(max(days, 0)))
    text = text.replace("{emoji}", rng.choice(EMOJIS))
    if append_days and "{days}" not in text:
        text = "%s（第%d天）" % (text, max(days, 1))
    return text.strip()
