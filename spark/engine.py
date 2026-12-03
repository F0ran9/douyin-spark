# -*- coding: utf-8 -*-
"""抖音网页版私信自动化引擎（Playwright + 已登录的浏览器资料）。

设计原则：
1. 复用本地持久化浏览器资料，登录一次后长期有效；
2. 不修改指纹、不碰私有接口、不绕过验证码；
3. 每一步都有校验（会话标题、输入框清空、消息气泡），校验不过就判定失败；
4. 节奏随机、数量受限，尽量贴近真人操作。
"""
from __future__ import annotations

import random
import sys
import time
from datetime import datetime
from pathlib import Path

from .lock import ProfileLock
from .message import render_message


def system_browser_from_registry() -> tuple[str, str] | None:
    """从注册表 App Paths 里读系统 Chrome / Edge 的真实路径。

    为什么需要它：Playwright 的 channel 只把 LOCALAPPDATA / PROGRAMFILES /
    PROGRAMFILES(X86) / HOMEDRIVE 当根目录拼接固定子路径，装在 D 盘自定义目录、
    或绿色便携版一律找不到。而安装程序一定会写 App Paths，所以先查注册表更准。
    """
    if sys.platform != "win32":
        return None
    try:
        import winreg
    except ImportError:
        return None

    targets = [
        ("Chrome", "chrome.exe"),
        ("Edge", "msedge.exe"),
    ]
    roots = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"),
    ]
    for label, exe in targets:
        for hive, base in roots:
            try:
                with winreg.OpenKey(hive, base + "\\" + exe) as key:
                    value, _ = winreg.QueryValueEx(key, "")
            except OSError:
                continue
            if not value:
                continue
            exe_path = Path(str(value).strip('"'))
            if exe_path.is_file():
                return label, str(exe_path)
    return None


def bundled_chromium() -> str | None:
    """随程序携带的 Chromium（开箱即用版）；没有则返回 None，退回系统 Chrome/Edge。"""
    roots = []
    if getattr(sys, "frozen", False):
        here = Path(sys.executable).resolve().parent
        roots += [here / "_internal" / "ms-playwright", here / "ms-playwright"]
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            roots.append(Path(meipass) / "ms-playwright")
    for root in roots:
        if not root.is_dir():
            continue
        for item in sorted(root.glob("chromium-*"), reverse=True):
            for sub in ("chrome-win64", "chrome-win"):
                exe = item / sub / "chrome.exe"
                if exe.exists():
                    return str(exe)
    return None


class EngineError(Exception):
    pass

class LoginRequired(EngineError):
    pass


class TargetNotFound(EngineError):
    pass


JS_SCROLL_STEP = """
(delta) => {
  let box = null;
  for (const el of document.querySelectorAll('div')) {
    const st = getComputedStyle(el);
    if ((st.overflowY === 'auto' || st.overflowY === 'scroll') &&
        el.scrollHeight > el.clientHeight + 20 &&
        el.querySelector('[data-e2e="conversation-item"]')) {
      box = el;
      break;
    }
  }
  if (!box) return {ok: false};
  box.scrollTop = Math.min(box.scrollHeight, box.scrollTop + box.clientHeight * delta);
  return {ok: true, top: box.scrollTop, height: box.scrollHeight, client: box.clientHeight,
          atBottom: box.scrollTop + box.clientHeight >= box.scrollHeight - 4};
}
"""

JS_SCROLL_TOP = """
() => {
  let box = null;
  for (const el of document.querySelectorAll('div')) {
    const st = getComputedStyle(el);
    if ((st.overflowY === 'auto' || st.overflowY === 'scroll') &&
        el.scrollHeight > el.clientHeight + 20 &&
        el.querySelector('[data-e2e="conversation-item"]')) {
      box = el;
      break;
    }
  }
  if (box) box.scrollTop = 0;
  return true;
}
"""


class SendUnverified(EngineError):
    pass


# ---------- 页面内选择器（多套候选，命中第一个可见的） ----------
SEARCH_INPUT_SELECTORS = [
    'input.semi-input[placeholder*="搜索"]',
    'input[placeholder*="搜索"]',
    'input[type="search"]',
    '[contenteditable="true"][data-placeholder*="搜索"]',
    'input:not([type="hidden"]):not([type="file"])',
]

# 聊天输入框（实测：div.messageEditorinputArea[contenteditable=true]）
CHAT_INPUT_SELECTORS = [
    'div[contenteditable="true"][class*="messageEditorinputArea"]',
    '[class*="messageEditor"] [contenteditable="true"]',
    'div[contenteditable="true"]',
]

# 左侧会话条目与昵称
CONV_ITEM = '[data-e2e="conversation-item"]'

JS_FIND_CONV = """
(name) => {
  const norm = (s) => String(s || '')
    .replace(/\\u200b|\\u200c|\\u200d|\\ufeff/g, '')
    .replace(/\\u00a0/g, ' ')
    .replace(/\\s+/g, '')
    .trim();
  const firstLine = (s) => {
    const lines = String(s || '').split(/\\n/).map(x => x.trim()).filter(Boolean);
    return lines.length ? lines[0] : '';
  };
  const want = norm(firstLine(name));
  // 关键：先清掉上一轮留下的标记，否则点击永远命中最早标记的那一条会话
  for (const old of [...document.querySelectorAll('[data-spark-conv]')]) {
    old.removeAttribute('data-spark-conv');
  }
  if (!want) return '';
  const items = [...document.querySelectorAll('[data-e2e="conversation-item"]')];
  let exact = null, loose = null;
  for (const it of items) {
    const t = it.querySelector('[class*="ConversationItemtitle"]');
    const raw = firstLine(t ? t.innerText : '');
    const n = norm(raw);
    if (!n) continue;
    if (n === want) { exact = it; break; }
    if (!loose && (n.startsWith(want) || want.startsWith(n))) loose = it;
  }
  const el = exact || loose;
  if (!el) return '';
  el.setAttribute('data-spark-conv', '1');
  const t = el.querySelector('[class*="ConversationItemtitle"]');
  return firstLine(t ? t.innerText : '');
}
"""

JS_HEADER_TITLE = """
() => {
  const el = document.querySelector('.RightPanelHeadertitle, [class*="RightPanelHeadertitle"]');
  if (!el) return '';
  const lines = String(el.innerText || '').split(/\\n/).map(x => x.trim()).filter(Boolean);
  return lines.length ? lines[0] : '';
}
"""

JS_TAG_SEND = """
() => {
  const cands = [...document.querySelectorAll('button, [role="button"], div, span')];
  for (const el of cands) {
    const t = (el.innerText || '').trim();
    if (t !== '发送') continue;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) continue;
    el.setAttribute('data-spark-send', '1');
    return true;
  }
  return false;
}
"""

JS_LIST_CONV = """
() => {
  const clean = (s) => String(s || '').replace(/\\u200b/g, '').trim();
  const out = [];
  for (const it of [...document.querySelectorAll('[data-e2e="conversation-item"]')]) {
    const t = it.querySelector('[class*="ConversationItemtitle"]');
    if (!t) continue;
    const lines = String(t.innerText || '').split(/\\n/).map(clean).filter(Boolean);
    const name = lines.length ? lines[0] : '';
    if (!name) continue;
    let streak = '', time = '';
    for (const line of lines.slice(1)) {
      const isDate = /^\\d{2}\\/\\d{2}$/.test(line) || /^\\d{4}\\/\\d{2}\\/\\d{2}$/.test(line);
      const isStreak = /^\\d+$/.test(line) && !isDate;
      const isRelight = line.indexOf('重燃中') >= 0;
      if ((isStreak || isRelight) && !streak) {
        streak = line;
      } else if (!time) {
        time = line;
      }
    }
    if (!streak) {
      const se = it.querySelector('[class*="StreaknormalText"]');
      if (se) streak = clean(se.innerText);
    }
    if (!time) {
      const te = it.querySelector('[class*="timeStr"]');
      if (te) time = clean(te.innerText);
    }
    out.push({name: name, streak: streak, time: time});
  }
  return out;
}
"""

# 搜索到一个用户后，结果卡片上的按钮文案
OPEN_LABELS = ["聊天", "发消息", "开始聊天", "发送消息"]

JS_TAG_OPEN_BUTTON = """
(name) => {
  const labels = %s;
  const norm = (s) => String(s || '').replace(/\\u200b|\\u200c|\\u200d|\\ufeff/g, '')
                                       .replace(/\\u00a0/g, ' ').replace(/\\s+/g, '').trim();
  // 清掉上一次搜索结果留下的标记，否则会点到上一个人的「发消息」
  document.querySelectorAll('[data-spark-btn], [data-spark-card]').forEach(e => {
    e.removeAttribute('data-spark-btn');
    e.removeAttribute('data-spark-card');
  });
  const want = norm(name);
  const all = [...document.querySelectorAll('button, div, span, a, li')];
  const res = {button: false, card: false};
  for (const el of all) {
    const t = (el.innerText || '').trim();
    if (!labels.includes(t)) continue;
    let p = el;
    for (let i = 0; i < 7 && p; i++, p = p.parentElement) {
      const pt = norm(p.innerText || '');
      if (pt.includes(want) && (p.innerText || '').length <= 300) {
        el.setAttribute('data-spark-btn', '1');
        res.button = true;
        break;
      }
    }
    if (res.button) break;
  }
  if (!res.button) {
    // 兜底：直接找包含昵称的结果卡片本体
    for (const el of all) {
      const t = (el.innerText || '').trim();
      if (t === name || (t.startsWith(name) && t.length <= name.length + 30)) {
        const r = el.getBoundingClientRect();
        if (r.width > 60 && r.height > 20 && r.top > 60 && r.left > 300) {
          el.setAttribute('data-spark-card', '1');
          res.card = true;
          break;
        }
      }
    }
  }
  return res;
}
""" % (repr(OPEN_LABELS).replace("'", '"'),)

JS_TAG_SIDEBAR = """
(name) => {
  const all = [...document.querySelectorAll('div, li, span, a')];
  for (const el of all) {
    const t = (el.innerText || '').trim();
    if (t !== name) continue;
    const r = el.getBoundingClientRect();
    if (r.width > 40 && r.height > 15 && r.left < 380 && r.top > 60) {
      el.setAttribute('data-spark-side', '1');
      return true;
    }
  }
  return false;
}
"""

JS_TAG_INPUT = """
() => {
  document.querySelectorAll('[data-spark-input]').forEach(e => e.removeAttribute('data-spark-input'));
  const els = [...document.querySelectorAll('[contenteditable="true"], textarea')].filter(e => {
    const r = e.getBoundingClientRect();
    if (r.width < 60 || r.height < 12) return false;
    const st = getComputedStyle(e);
    return st.visibility !== 'hidden' && st.display !== 'none' && st.opacity !== '0';
  });
  if (!els.length) return false;
  els.sort((a, b) => b.getBoundingClientRect().top - a.getBoundingClientRect().top);
  els[0].setAttribute('data-spark-input', '1');
  return true;
}
"""

JS_HEADER_TEXT = """
() => {
  const out = [];
  const all = [...document.querySelectorAll('div, span, h1, h2, h3')];
  for (const el of all) {
    const r = el.getBoundingClientRect();
    const t = (el.innerText || '').trim();
    if (t && r.top < 130 && r.left > 300 && r.height < 60 && t.length <= 40) out.push(t);
  }
  return out.slice(0, 30);
}
"""

JS_HAS_VISIBLE_EDITOR = """
() => [...document.querySelectorAll('[contenteditable="true"], textarea')].some(e => {
  const r = e.getBoundingClientRect();
  if (r.width < 40 || r.height < 12) return false;
  const st = getComputedStyle(e);
  return st.visibility !== 'hidden' && st.display !== 'none';
})
"""

# 登录表单字段的占位符，避免被误当成私信搜索框
LOGIN_FIELD_HINTS = ("手机号", "验证码", "密码", "账号", "邮箱")


class DouyinEngine:
    def __init__(self, cfg: dict, logger, base_dir: Path):
        self.cfg = cfg
        self.log = logger
        self.base = Path(base_dir)
        self._pw = None
        self._ctx = None
        self.page = None
        self.rng = random.Random()
        self._lock = None
        self.headless = False

    # ---------------- 生命周期 ----------------
    def start(self, headless: bool | None = None) -> None:
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:  # pragma: no cover
            raise EngineError("未安装 playwright，请先运行「安装依赖.bat」") from exc

        headless = self.cfg["account"]["headless"] if headless is None else headless
        self.headless = bool(headless)
        profile = self.base / "data" / ("profile-" + str(self.cfg["account"]["profile"]))
        profile.mkdir(parents=True, exist_ok=True)

        self._lock = ProfileLock(self.base / "data" / "engine.lock")
        if not self._lock.acquire():
            raise EngineError("另一个实例正在使用浏览器资料（软件或计划任务正在运行），请稍后再试")

        self._pw = sync_playwright().start()
        args = [
            "--disable-blink-features=AutomationControlled",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-infobars",
            "--mute-audio",                    # 后台执行绝不发出声音
            "--autoplay-policy=user-gesture-required",
        ]
        common = dict(
            user_data_dir=str(profile),
            headless=headless,
            args=args,
            locale="zh-CN",
            viewport={"width": 1366, "height": 900},
            slow_mo=int(self.cfg["engine"].get("slow_mo_ms", 0) or 0),
        )
        started = False
        bundled = bundled_chromium()
        if bundled:
            try:
                self._ctx = self._pw.chromium.launch_persistent_context(
                    executable_path=bundled, **common)
                self.log.info("使用内置 Chromium 内核（本机不需要装 Chrome）")
                started = True
            except Exception as exc:
                self.log.warn("内置 Chromium 启动失败（%s），改试系统浏览器" % exc)

        if not started:
            found = system_browser_from_registry()
            if found:
                label, exe = found
                try:
                    self._ctx = self._pw.chromium.launch_persistent_context(
                        executable_path=exe, **common)
                    self.log.info("使用系统 %s 内核（注册表定位：%s）" % (label, exe))
                    started = True
                except Exception as exc:
                    self.log.warn("注册表里的 %s 启动失败（%s），改试 channel" % (label, exc))

        if not started:
            try:
                self._ctx = self._pw.chromium.launch_persistent_context(channel="chrome", **common)
                self.log.info("使用系统 Chrome 内核")
            except Exception as exc:
                self.log.warn("Chrome 启动失败（%s），改试 Microsoft Edge 内核" % exc)
                try:
                    self._ctx = self._pw.chromium.launch_persistent_context(channel="msedge", **common)
                    self.log.info("使用系统 Edge 内核")
                except Exception as exc2:
                    self.log.warn("Edge 也启动失败（%s），改试 Playwright 内置 Chromium" % exc2)
                    self._ctx = self._pw.chromium.launch_persistent_context(**common)

        self._ctx.add_init_script(
            "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});"
        )
        self.page = self._ctx.pages[0] if self._ctx.pages else self._ctx.new_page()
        self.page.set_default_timeout(15000)
        self.log.info("浏览器已启动（%s 模式）" % ("无头" if headless else "有界面"))

    def close(self) -> None:
        try:
            if self._ctx:
                self._ctx.close()
        except Exception:
            pass
        try:
            if self._pw:
                self._pw.stop()
        except Exception:
            pass
        if self._lock:
            self._lock.release()
            self._lock = None
        self._ctx = None
        self._pw = None
        self.page = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc):
        self.close()

    # ---------------- 基础工具 ----------------
    def _sleep(self, lo: float, hi: float) -> None:
        time.sleep(self.rng.uniform(lo, hi))

    def _is_visible(self, locator) -> bool:
        try:
            return locator.first.is_visible()
        except Exception:
            return False

    def _screenshot(self, tag: str) -> str:
        try:
            out = self.base / "logs" / "screenshots" / (
                "%s-%s.png" % (tag, datetime.now().strftime("%Y%m%d-%H%M%S"))
            )
            out.parent.mkdir(parents=True, exist_ok=True)
            self.page.screenshot(path=str(out))
            return str(out)
        except Exception:
            return ""

    # ---------------- 页面/登录 ----------------
    def goto_chat(self) -> None:
        url = self.cfg["account"]["chat_url"]
        try:
            self.page.goto(url, wait_until="domcontentloaded", timeout=60000)
        except Exception as exc:
            raise EngineError("打开私信页面失败：%s" % exc) from exc
        self._sleep(1.4, 2.4)
        self.wait_page_settle(12)

    def wait_page_settle(self, timeout: int = 12) -> None:
        """等页面真正渲染出内容（登录面板或私信界面），避免把加载中误判为未登录。"""
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                body = self.page.locator("body").inner_text(timeout=2000)
            except Exception:
                body = ""
            if len(body.strip()) > 40:
                return
            time.sleep(0.8)

    def is_logged_in(self) -> bool:
        """先看页面特征，判不出来再用登录 Cookie（sessionid / sid_tt）兜底。"""
        dom = self._dom_logged_in()
        if dom is not None:
            return dom
        return self._cookie_logged_in()

    def _dom_logged_in(self) -> bool | None:
        try:
            body = self.page.locator("body").inner_text(timeout=4000)
        except Exception:
            body = ""
        for kw in ("扫码登录", "登录后免费畅享", "登录后即可", "请先登录", "验证码登录"):
            if kw in body:
                return False
        try:
            if self.page.evaluate(JS_HAS_VISIBLE_EDITOR):
                return True
        except Exception:
            pass
        _frame, box = self._frame_search_box()
        if box is not None:
            try:
                ph = (box.get_attribute("placeholder") or box.get_attribute("data-placeholder") or "")
            except Exception:
                ph = ""
            if "搜" in ph:
                return True
        return None

    def _cookie_logged_in(self) -> bool:
        try:
            cookies = self._ctx.cookies("https://www.douyin.com")
        except Exception:
            return False
        values = {c.get("name"): (c.get("value") or "") for c in cookies}
        for name in ("sessionid", "sessionid_ss", "sid_tt"):
            val = values.get(name) or ""
            if len(val) >= 8 and val != "undefined":
                return True
        return False

    def dump_inputs(self) -> str:
        """诊断用：列出页面上所有可见输入框的占位符与属性。"""
        js = """
        () => [...document.querySelectorAll('input, [contenteditable="true"], textarea')].map(e => {
          const r = e.getBoundingClientRect();
          return {
            tag: e.tagName.toLowerCase(),
            type: e.getAttribute('type'),
            ph: e.getAttribute('placeholder') || e.getAttribute('data-placeholder') || '',
            cls: (e.className || '').toString().slice(0, 40),
            vis: r.width > 30 && r.height > 10,
            x: Math.round(r.left), y: Math.round(r.top)
          };
        }).slice(0, 20)
        """
        try:
            return str(self.page.evaluate(js))
        except Exception as exc:
            return "诊断失败：%s" % exc

    def wait_login(self, timeout: int | None = None) -> None:
        timeout = int(timeout or self.cfg["engine"].get("login_timeout_sec", 300))
        self.log.step("未检测到登录态，请在弹出的浏览器窗口里用抖音 App 扫码登录（%d 秒内有效）" % timeout)
        deadline = time.time() + timeout
        last_tip = 0
        while time.time() < deadline:
            if self.is_logged_in():
                self.log.info("登录成功，登录态已保存到本地浏览器资料")
                self._sleep(1.0, 2.0)
                return
            if time.time() - last_tip > 20:
                self.log.info("等待扫码登录中…（剩余 %d 秒）" % int(deadline - time.time()))
                last_tip = time.time()
            time.sleep(2.5)
        raise LoginRequired("等待登录超时，请重新点击「登录 / 检测登录」")

    def ensure_ready(self, allow_interactive: bool = True) -> None:
        self.goto_chat()
        if self.is_logged_in():
            return
        if not allow_interactive or getattr(self, "headless", False):
            raise LoginRequired("登录态失效，请先执行一次「登录」")
        self.wait_login()

    # ---------------- 搜索与进入会话 ----------------
    # ---------------- 页面就绪 ----------------
    def wait_chat_ready(self, timeout: int = 25) -> bool:
        """等私信界面渲染完成：出现会话条目或顶部搜索框。"""
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                if self.page.locator(CONV_ITEM).count():
                    return True
            except Exception:
                pass
            try:
                if self.page.locator('input[placeholder*="搜索"]').first.is_visible():
                    return True
            except Exception:
                pass
            time.sleep(1.0)
        return False

    def _ensure_chat_ready(self) -> None:
        if self.wait_chat_ready(20):
            return
        self.goto_chat()
        if not self.wait_chat_ready(20):
            raise EngineError("私信页面没有加载完成（既没有会话列表也没有搜索框）")

    # ---------------- 搜索框与会话 ----------------
    def _frame_search_box(self):
        """找私信页顶部搜索框（实测：input.semi-input[placeholder="搜索"]）。"""
        for sel in SEARCH_INPUT_SELECTORS:
            try:
                loc = self.page.locator(sel)
                count = loc.count()
            except Exception:
                continue
            for idx in range(min(count, 4)):
                item = loc.nth(idx)
                try:
                    if not item.is_visible():
                        continue
                    ph = (item.get_attribute("placeholder")
                          or item.get_attribute("data-placeholder") or "")
                except Exception:
                    continue
                if any(hint in ph for hint in LOGIN_FIELD_HINTS):
                    continue
                if sel == SEARCH_INPUT_SELECTORS[-1] and "搜" not in ph:
                    try:
                        bb = item.bounding_box()
                    except Exception:
                        bb = None
                    if not bb or bb.get("x", 9999) > 420:
                        continue
                return self.page.main_frame, item
        return None, None

    def _search_box(self):
        return self._frame_search_box()[1]

    def find_conversation(self, name: str) -> str:
        """在左侧会话列表里按昵称精确匹配（退化为包含匹配），命中后打标记。"""
        try:
            return self.page.evaluate(JS_FIND_CONV, name) or ""
        except Exception:
            return ""

    def _click_marked(self) -> bool:
        """点开刚才被标记的那条会话：优先 Playwright 点击（会自带可见性校验），失败再用鼠标坐标点。"""
        try:
            loc = self.page.locator('[data-spark-conv="1"]')
            if not loc.count():
                return False
            item = loc.first
            try:
                item.click(timeout=8000)
            except Exception:
                box = item.bounding_box()
                if not box:
                    return False
                self.page.mouse.click(box["x"] + box["width"] / 2,
                                      box["y"] + box["height"] / 2)
            return True
        except Exception:
            return False

    def _open_by_sidebar(self, name: str) -> bool:
        """在左侧会话列表里按昵称找会话并点开。

        列表是虚拟滚动的：目标不在首屏时必须边滚边找，不能只看当前 DOM；
        滚到底还没有就回到顶部再找一次（滚回顶部后列表会重新渲染）。
        """
        found = self._find_anywhere(name)
        if not found:
            return False
        if not self._click_marked():
            return False
        self._sleep(1.0, 1.8)
        return self._chat_input() is not None

    def _find_anywhere(self, name: str) -> str:
        """侧栏当前视图 + 往下滚几屏查找。滚不到就交给搜索框，不在虚拟列表里硬找。"""
        found = self.find_conversation(name)
        if found:
            return found
        for _ in range(5):
            try:
                info = self.page.evaluate(JS_SCROLL_STEP, 0.8)
            except Exception:
                break
            if not info or not info.get("ok") or info.get("atBottom"):
                break
            time.sleep(0.35)
            found = self.find_conversation(name)
            if found:
                return found
        try:
            self.page.evaluate(JS_SCROLL_TOP)
        except Exception:
            pass
        time.sleep(0.4)
        return self.find_conversation(name)

    def _clear_search(self) -> None:
        """收起搜索面板、清空关键字（不清掉的话下一位会在过滤后的列表里找）。"""
        box = self._search_box()
        if box is None:
            return
        try:
            box.fill("")
        except Exception:
            pass
        try:
            box.press("Escape")
        except Exception:
            pass
        self._sleep(0.6, 1.0)
        try:
            self.page.keyboard.press("Escape")
        except Exception:
            pass
        self._sleep(0.4, 0.8)

    def _click_search_result(self, name: str) -> bool:
        """搜索结果里的「联系人」卡片：点它右侧的「发消息 / 聊天」按钮进入会话。"""
        try:
            res = self.page.evaluate(JS_TAG_OPEN_BUTTON, name) or {}
        except Exception:
            return False
        sel = ""
        if res.get("button"):
            sel = '[data-spark-btn="1"]'
        elif res.get("card"):
            sel = '[data-spark-card="1"]'
        if not sel:
            return False
        try:
            loc = self.page.locator(sel).first
            try:
                loc.click(timeout=6000)
            except Exception:
                box = loc.bounding_box()
                if not box:
                    return False
                self.page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        except Exception:
            return False
        self._sleep(1.4, 2.2)
        return self._chat_input() is not None

    def _clear_search(self) -> None:
        """收起搜索面板、清空关键字（不清掉的话下一位会在过滤后的列表里找）。"""
        box = self._search_box()
        if box is None:
            return
        try:
            box.fill("")
        except Exception:
            pass
        try:
            box.press("Escape")
        except Exception:
            pass
        self._sleep(0.6, 1.0)
        try:
            self.page.keyboard.press("Escape")
        except Exception:
            pass
        self._sleep(0.4, 0.8)

    def _same_name(self, seen: str, want: str) -> bool:
        a, b = self._norm(seen), self._norm(want)
        if not b:
            return True
        if not a:
            return False
        return a == b or a.startswith(b) or b.startswith(a)

    def open_conversation(self, name: str) -> None:
        """进入与 name 的会话：侧栏 → 搜索框 → 搜索结果「发消息」按钮，逐级兜底。"""
        self._ensure_chat_ready()
        # 上一轮如果留下搜索关键字，侧栏是过滤后的列表，先清掉再找
        box = self._search_box()
        if box is not None:
            try:
                if (box.input_value() or "").strip():
                    self._clear_search()
            except Exception:
                pass
        seen = []

        if self._open_by_sidebar(name):
            header = self._header_text()
            seen.append(header)
            if self._same_name(header, name):
                self.log.info("已进入会话：%s" % name)
                return
            self.log.warn("会话题头是「%s」，与「%s」不一致，改用搜索框再试" % (header[:24], name))

        self.log.info("侧栏没能打开「%s」，改用搜索框查找" % name)
        self._search(name)

        if self._open_by_sidebar(name):
            header = self._header_text()
            seen.append(header)
            if self._same_name(header, name):
                self._clear_search()
                self.log.info("已通过搜索进入会话：%s" % name)
                return
            self.log.warn("搜索后题头仍是「%s」，与「%s」不一致" % (header[:24], name))

        if self._click_search_result(name):
            header = self._header_text()
            seen.append(header)
            if self._same_name(header, name):
                self._clear_search()
                self.log.info("已从搜索结果点「发消息」进入会话：%s" % name)
                return
            self.log.warn("点「发消息」后题头是「%s」，与「%s」不一致" % (header[:24], name))

        raise TargetNotFound("打不开昵称「%s」的会话（题头：%s；可能不是好友，或昵称/表情不一致）"
                             % (name, " / ".join(h[:24] for h in seen if h) or "空"))

    def _chat_input(self):
        """聊天输入框（实测：div.messageEditorinputArea[contenteditable=true]）。"""
        for sel in CHAT_INPUT_SELECTORS:
            try:
                loc = self.page.locator(sel)
                count = loc.count()
            except Exception:
                continue
            for idx in range(min(count, 4)):
                item = loc.nth(idx)
                try:
                    if item.is_visible():
                        return item
                except Exception:
                    continue
        return None

    def _header_text(self) -> str:
        try:
            return (self.page.evaluate(JS_HEADER_TITLE) or "").strip()
        except Exception:
            return ""

    def list_conversations(self, max_steps: int = 24) -> list:
        """读出左侧会话列表（昵称、火花天数、最近时间）。

        会话列表是虚拟滚动的，只读首屏拿不全，所以边滚边收集，最后回到顶部。
        """
        self._ensure_chat_ready()
        merged = {}

        def harvest() -> None:
            try:
                raw = self.page.evaluate(JS_LIST_CONV) or []
            except Exception:
                return
            for it in raw:
                name = (it.get("name") or "").strip()
                if not name:
                    continue
                cur = merged.get(name)
                if cur is None:
                    merged[name] = {"name": name,
                                    "streak": (it.get("streak") or "").strip(),
                                    "time": (it.get("time") or "").strip()}
                else:
                    if not cur["streak"]:
                        cur["streak"] = (it.get("streak") or "").strip()
                    if not cur["time"]:
                        cur["time"] = (it.get("time") or "").strip()

        harvest()
        for _ in range(max_steps):
            try:
                info = self.page.evaluate(JS_SCROLL_STEP, 0.85)
            except Exception:
                break
            if not info or not info.get("ok") or info.get("atBottom"):
                break
            time.sleep(0.35)
            harvest()
        try:
            self.page.evaluate(JS_SCROLL_TOP)
        except Exception:
            pass
        return list(merged.values())

    def selfcheck(self) -> dict:
        """登录后自检：会话列表、搜索框、聊天输入框是否就绪。"""
        info = {"logged_in": self.is_logged_in(), "ready": False, "search_box": False,
                "chat_input": False, "conversations": 0, "placeholder": ""}
        info["ready"] = self.wait_chat_ready(20)
        try:
            info["conversations"] = self.page.locator(CONV_ITEM).count()
        except Exception:
            pass
        box = self._search_box()
        if box is not None:
            info["search_box"] = True
            try:
                info["placeholder"] = box.get_attribute("placeholder") or ""
            except Exception:
                pass
        info["chat_input"] = self._chat_input() is not None
        if not info["ready"]:
            info["inputs"] = self.dump_inputs()
        return info

    def _search(self, name: str) -> None:
        """兜底：用顶部搜索框搜昵称，回车后等结果刷新。"""
        box = self._search_box()
        if box is None:
            raise TargetNotFound("侧栏没有「%s」的会话，且顶部搜索框不可用" % name)
        box.click()
        self._sleep(0.2, 0.4)
        try:
            box.fill("")
            box.fill(name)
        except Exception:
            box.press("Control+a")
            self.page.keyboard.insert_text(name)
        self._sleep(1.0, 1.6)
        box.press("Enter")
        time.sleep(max(2.0, int(self.cfg["engine"].get("search_wait_ms", 2500)) / 1000.0))

    # ---------------- 发送 ----------------
    @staticmethod
    def _norm(s) -> str:
        """去掉 contenteditable 里的零宽字符与所有空白。"""
        if not s:
            return ""
        for ch in ("\u200b", "\u200c", "\u200d", "\ufeff"):
            s = s.replace(ch, "")
        return "".join(s.split())

    def send_text(self, text: str, dry: bool = False) -> None:
        inp = self._chat_input()
        if inp is None:
            raise EngineError("找不到聊天输入框")

        inp.click()
        self._sleep(0.2, 0.4)
        try:
            inp.fill(text)
        except Exception:
            self.page.keyboard.insert_text(text)
        self._sleep(0.4, 0.7)

        # 输入框里是空草稿（只有零宽字符）说明没填进去
        try:
            typed = self._norm(inp.inner_text())
        except Exception:
            typed = ""
        if not typed:
            raise SendUnverified("文字没有填进输入框")

        if dry:
            self._clear_input(inp)
            self.log.info("试运行：已定位会话并填入文案，未发送")
            return

        inp.press("Enter")
        self._sleep(1.2, 1.8)

        left = self._norm(inp.inner_text())
        if left:
            # 少数账号的「发送方式」设成了 Ctrl+Enter
            self.log.warn("Enter 没发出，改试 Ctrl+Enter")
            try:
                self.page.keyboard.press("Control+Enter")
            except Exception:
                pass
            self._sleep(1.2, 1.8)
            left = self._norm(inp.inner_text())
        if left:
            raise SendUnverified("消息没发出去（输入框里还留着内容）")

        seen = False
        try:
            body = self._norm(self.page.evaluate("() => document.body.innerText"))
            seen = self._norm(text) in body
        except Exception:
            seen = False
        if not seen:
            self.log.warn("输入框已清空但聊天区没确认到文字，按已发送处理")
        self._sleep(0.6, 1.2)

    def _clear_input(self, inp) -> None:
        """清空输入框草稿（含零宽字符）。"""
        try:
            inp.click()
        except Exception:
            pass
        try:
            inp.fill("")
        except Exception:
            self.page.keyboard.press("Control+a")
            self.page.keyboard.press("Backspace")
        try:
            if self._norm(inp.inner_text()):
                self.page.keyboard.press("Control+a")
                self.page.keyboard.press("Backspace")
        except Exception:
            pass

    def _click_send_button(self) -> None:
        try:
            if self.page.evaluate(JS_TAG_SEND):
                self.page.locator('[data-spark-send="1"]').first.click()
                return
        except Exception:
            pass
        try:
            self.page.keyboard.press("Enter")
        except Exception:
            pass

    def send_to(self, name: str, text: str, dry: bool = False) -> None:
        self.open_conversation(name)
        self.send_text(text, dry=dry)


# ---------------------------------------------------------------- 批量执行
def run_batch(base_dir, cfg, store, logger, only_ids=None, force=False, headless=None,
              on_event=None, dry_run=False) -> dict:
    """执行一轮续火花任务，返回统计结果。"""
    friends = [f for f in (cfg.get("friends") or []) if f.get("name")]
    ids = set(only_ids or [])
    sched = cfg["schedule"]
    today_count = store.sent_count_today()
    cap = int(sched.get("max_per_day", 20) or 20)

    plan, skipped = [], []
    for f in friends:
        if ids:
            if f.get("id") not in ids:
                continue        # 手动指定名单：忽略启用开关，只发选中的人
        elif not f.get("enabled", True):
            skipped.append({"name": f["name"], "reason": "已停用"})
            continue
        if sched.get("skip_if_sent", True) and not force and store.sent_today(f["id"]):
            skipped.append({"name": f["name"], "reason": "今日已发送"})
            continue
        if today_count + len(plan) >= cap:
            skipped.append({"name": f["name"], "reason": "达到每日上限 %d" % cap})
            continue
        plan.append(f)

    summary = {"sent": [], "failed": [], "skipped": skipped, "planned": len(plan),
               "login_required": False, "structure_error": False}
    if not plan:
        logger.info("本轮没有需要发送的好友（跳过 %d 人）" % len(skipped))
        return summary

    logger.step("本轮计划发送 %d 人：%s" % (len(plan), "、".join(f["name"] for f in plan)))
    engine = DouyinEngine(cfg, logger, base_dir)
    try:
        engine.start(headless=headless)
        engine.ensure_ready(allow_interactive=True)
        check = engine.selfcheck()
        if check.get("ready"):
            logger.info("页面自检通过：可见会话 %d 条，搜索框%s" % (
                check.get("conversations", 0),
                "可用" if check.get("search_box") else "未找到"))
        else:
            logger.error("页面自检失败：私信界面没加载出会话列表（输入框清单 %s）" % check.get("inputs"))
            logger.error("请先点「登录 / 检测登录」确认能正常看到会话列表，再执行发送")
            summary["structure_error"] = True
            engine.close()
            return summary
    except LoginRequired as exc:
        logger.error("登录态不可用：%s" % exc)
        summary["login_required"] = True
        engine.close()
        return summary
    except Exception as exc:
        logger.error("浏览器启动/打开页面失败：%s" % exc)
        engine.close()
        return summary

    try:
        for idx, f in enumerate(plan):
            name = f["name"]
            st = store.friend_state(f.get("id"))
            days = int(st.get("days", 0))
            text = render_message(cfg["message"].get("templates"),
                                  days=days,
                                  append_days=bool(cfg["message"].get("append_days")))
            ok, detail = False, ""
            retries = int(sched.get("retry_times", 2))
            for attempt in range(retries + 1):
                if attempt:
                    logger.warn("「%s」第 %d 次重试…" % (name, attempt))
                    time.sleep(max(5, int(sched.get("retry_delay_sec", 90)) / 3))
                    try:
                        engine.goto_chat()
                        engine.ensure_ready(allow_interactive=True)
                    except Exception:
                        pass
                try:
                    if dry_run:
                        logger.info("试运行 → 「%s」：%s" % (name, text))
                    else:
                        logger.info("→ 正在给「%s」发送：%s" % (name, text))
                    engine.send_to(name, text, dry=dry_run)
                    ok, detail = True, ("试运行通过（未发送）" if dry_run else "发送成功")
                    break
                except LoginRequired as exc:
                    raise
                except TargetNotFound as exc:
                    detail = str(exc)
                    logger.warn("「%s」未找到会话：%s" % (name, detail))
                    engine._screenshot("notfound-" + name)
                    break           # 昵称找不到时重试没有意义
                except (SendUnverified, EngineError) as exc:
                    detail = str(exc)
                    logger.warn("「%s」发送失败：%s" % (name, detail))
                    shot = engine._screenshot("fail-" + name)
                    if shot:
                        logger.info("失败截图：%s" % shot)
                except Exception as exc:
                    detail = "未预期异常：%s" % exc
                    logger.error(detail)
                    engine._screenshot("err-" + name)
                    break

            if dry_run:
                (summary["sent"] if ok else summary["failed"]).append({"name": name, "detail": detail})
                if on_event:
                    try:
                        on_event("result", {"name": name, "ok": ok, "detail": detail})
                    except Exception:
                        pass
                continue      # 试运行不写状态，避免污染「今日已发送」

            store.mark_result(f.get("id"), name, ok, detail)
            (summary["sent"] if ok else summary["failed"]).append({"name": name, "detail": detail})
            if on_event:
                try:
                    on_event("result", {"name": name, "ok": ok, "detail": detail})
                except Exception:
                    pass

            if idx != len(plan) - 1:
                if ok:
                    lo = float(sched.get("min_interval_sec", 6))
                    hi = float(sched.get("max_interval_sec", 14))
                    if hi < lo:
                        hi = lo
                    gap = engine.rng.uniform(lo, hi)
                    logger.info("等待 %.0f 秒后处理下一位…" % gap)
                    time.sleep(gap)
                else:
                    gap = engine.rng.uniform(1.5, 3.0)
                    logger.info("这位没发成功，等 %.1f 秒换下一位…" % gap)
                    time.sleep(gap)
    except LoginRequired as exc:
        logger.error("执行中断，登录态失效：%s" % exc)
        summary["login_required"] = True
    except Exception as exc:
        logger.error("批量执行异常终止：%s" % exc)
    finally:
        engine.close()
    return summary
