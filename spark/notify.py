# -*- coding: utf-8 -*-
"""关键事件提醒：登录失效时给用户一个看得见的信号。

三层手段，全部零依赖：
1. `beep()`    —— 系统提示音（后台跑着也能听见）
2. `toast()`   —— Windows 10/11 通知中心气泡（不阻塞，失败返回 False）
3. `popup()`   —— 置顶 MessageBox，60 秒自动消失（不阻塞太久）

GUI 模式下由界面自己画横幅 + 弹窗，这里只负责声音和「无人值守」场景。
"""
from __future__ import annotations

import subprocess
import sys

_CREATE_NO_WINDOW = 0x08000000


def beep() -> None:
    """系统警告音；没有声卡/静音时静默失败。"""
    try:
        import winsound
        winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
    except Exception:
        pass


def _ps_quote(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def toast(title: str, message: str, timeout: int = 8) -> bool:
    """Windows 通知中心气泡。成功返回 True，任何异常都返回 False（调用方自行降级）。"""
    if sys.platform != "win32":
        return False
    xml = (
        "<toast><visual><binding template='ToastGeneric'>"
        "<text>%s</text><text>%s</text>"
        "</binding></visual><audio silent='true'/></toast>"
    ) % (_ps_quote(title), _ps_quote(message))
    script = (
        "$ErrorActionPreference='Stop';"
        "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType=WindowsRuntime] | Out-Null;"
        "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType=WindowsRuntime] | Out-Null;"
        "$x=New-Object Windows.Data.Xml.Dom.XmlDocument;"
        "$x.LoadXml('%s');"
        "$t=[Windows.UI.Notifications.ToastNotification]::new($x);"
        "$id='{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe';"
        "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show($t)"
    ) % xml.replace("'", "''")
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", script],
            capture_output=True, timeout=timeout, creationflags=_CREATE_NO_WINDOW,
        )
        return proc.returncode == 0
    except Exception:
        return False


def popup(title: str, message: str, timeout_sec: int = 60) -> bool:
    """置顶弹窗，默认 60 秒自动关闭，避免把计划任务挂死。"""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        flags = 0x0 | 0x10 | 0x10000 | 0x40000 | 0x1000  # OK|ERROR|SETFOREGROUND|TOPMOST|SYSTEMMODAL
        try:
            fn = ctypes.windll.user32.MessageBoxTimeoutW
            fn.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p,
                           ctypes.c_uint, ctypes.c_uint, ctypes.c_uint]
            fn.restype = ctypes.c_int
            fn(None, message, title, flags, 0, int(timeout_sec * 1000))
            return True
        except Exception:
            ctypes.windll.user32.MessageBoxW(None, message, title, flags)
            return True
    except Exception:
        return False


def login_expired_text(ever_sent: bool, sent_today: int = 0) -> tuple[str, str]:
    """返回 (标题, 正文)。有成功历史才叫「过期」，否则是「还没登录」。"""
    if ever_sent:
        title = "抖音续火花：登录已过期"
        body = (
            "检测到抖音登录态失效，本轮没有发送任何消息。\n\n"
            "这会导致今天的火花中断。请打开「抖音续火花」，点「登录 / 检测登录」重新扫码。"
        )
        if sent_today:
            body += "\n\n今天已成功发送 %d 人。" % sent_today
        return title, body
    title = "抖音续火花：还没登录"
    body = (
        "自动任务运行时发现还没登录抖音，本轮没有发送任何消息。\n\n"
        "请打开「抖音续火花」，点「登录 / 检测登录」用抖音 App 扫码。"
    )
    return title, body


def alert_login_expired(base, store, logger, source: str = "", popup: bool = True,
                        silent: bool = False) -> dict:
    """无人值守场景的统一提醒：记状态 + 响一声 + 通知/弹窗。返回提醒信息。"""
    sent_today = 0
    try:
        sent_today = int(store.run_info().get("sent", 0) or 0)
    except Exception:
        pass
    ever = False
    try:
        ever = bool(store.ever_sent())
    except Exception:
        ever = True
    try:
        info = store.mark_login_expired(reason="登录态失效，本轮未发送", source=source)
    except Exception:
        info = {"ts": "", "ever_sent": ever}

    title, body = login_expired_text(ever, sent_today)
    try:
        logger.error("%s：请点「登录 / 检测登录」重新扫码" % title.replace("抖音续火花：", ""))
    except Exception:
        pass

    if silent:
        return info
    beep()
    if popup:
        if not toast(title, body.replace("\n\n", "\n")):
            popup_window(title, body)
    return info


def popup_window(title: str, body: str) -> None:
    popup(title, body)
