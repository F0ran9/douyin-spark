# -*- coding: utf-8 -*-
"""抖音续火花助手 —— 桌面界面。"""
from __future__ import annotations

import os
import queue
import random
import threading
import tkinter as tk
import uuid
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from .config import save_config
from .engine import DouyinEngine, LoginRequired, run_batch
from .scheduler import Scheduler
from .state import ensure_friend_ids

MODE_LABELS = {"窗口内随机": "window", "固定时刻": "fixed", "仅手动": "manual"}
MODE_REVERSE = {v: k for k, v in MODE_LABELS.items()}

# ---- 视觉规范（浅色卡片 + 抖音红强调色） ----
FONT = "Microsoft YaHei UI"
BG = "#f2f3f5"
CARD = "#ffffff"
BORDER = "#e4e7ec"
TEXT = "#171a1f"
MUTED = "#8b93a1"
ACCENT = "#fe2c55"
ACCENT_DARK = "#e11f46"
DARK_BTN = "#1b1f26"
LOG_BG = "#11151c"
LOG_FG = "#d9dee8"


def _button(parent, text, cmd, kind="ghost", width=None):
    """扁平按钮：primary=红色实心，dark=深色实心，ghost=白底描边。"""
    base = dict(text=text, command=cmd, bd=0, relief="flat", cursor="hand2",
                font=(FONT, 9), padx=14, pady=6, highlightthickness=0)
    if width:
        base["width"] = width
    if kind == "primary":
        base.update(bg=ACCENT, fg="#ffffff", activebackground=ACCENT_DARK,
                    activeforeground="#ffffff", font=(FONT, 9, "bold"))
    elif kind == "dark":
        base.update(bg=DARK_BTN, fg="#ffffff", activebackground="#333a45",
                    activeforeground="#ffffff")
    else:
        base.update(bg="#f6f7f9", fg="#333a45", activebackground="#eceef2",
                    activeforeground=TEXT, highlightthickness=1, highlightbackground="#e1e5eb")
    return tk.Button(parent, **base)


def _card(parent):
    """白色卡片：1px 描边，替代 ttk.LabelFrame。"""
    return tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)


def _title(parent, text, sub=None):
    head = tk.Frame(parent, bg=CARD)
    tk.Label(head, text=text, bg=CARD, fg=TEXT, font=(FONT, 10, "bold")).pack(side="left")
    if sub:
        tk.Label(head, text=sub, bg=CARD, fg=MUTED, font=(FONT, 8)).pack(side="left", padx=(8, 0))
    return head


class SparkApp:
    def __init__(self, root: tk.Tk, base_dir: Path, cfg: dict, store, logger):
        self.root = root
        self.base = Path(base_dir)
        self.cfg = cfg
        self.store = store
        self.logger = logger
        self.logger.sink = self._log_sink

        self.q: "queue.Queue" = queue.Queue()
        self._busy = False
        self._busy_lock = threading.Lock()

        self._build()
        self._load_settings()
        self.refresh()
        self._tick()

        self.scheduler = Scheduler(lambda: self.cfg, self.store, self._on_due, self.logger)
        if os.environ.get("SPARK_NO_SCHEDULER") != "1":  # 截图/自检时可禁用自动执行
            self.scheduler.start()

        self.root.after(150, self._drain)  # 启动日志/事件泵（不调用它，界面日志永远不刷新）
        self.root.after(400, self._check_login_alert)  # 上次若因登录失效失败，开机就提醒

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ================= 界面搭建 =================
    def _build(self):
        self.root.title("抖音续火花助手")
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.root.geometry("%dx%d" % (min(1380, sw - 40), min(830, sh - 110)))
        self.root.minsize(1180, 660)
        self.root.configure(bg=BG)

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT,
                        rowheight=30, borderwidth=0, font=(FONT, 9))
        style.configure("Treeview.Heading", background="#fafbfc", foreground=MUTED,
                        font=(FONT, 9), relief="flat", borderwidth=0, padding=(8, 6))
        style.map("Treeview.Heading", background=[("active", "#fafbfc")])
        style.map("Treeview", background=[("selected", "#ffe3ea")], foreground=[("selected", TEXT)])
        style.configure("Card.TCheckbutton", background=CARD, foreground=TEXT, font=(FONT, 9))
        style.map("Card.TCheckbutton", background=[("active", CARD)])
        style.configure("TEntry", fieldbackground="#fbfbfd", bordercolor=BORDER, padding=4)
        style.configure("TCombobox", fieldbackground="#fbfbfd", padding=4)
        style.configure("TScrollbar", background="#d7dbe2", troughcolor=CARD, borderwidth=0,
                        arrowsize=12)

        # ---------------- 顶栏 ----------------
        self.header = header = tk.Frame(self.root, bg=CARD)
        header.pack(fill="x")
        bar = tk.Frame(header, bg=CARD)
        bar.pack(fill="x", padx=16, pady=10)
        brand = tk.Frame(bar, bg=CARD)
        brand.pack(side="left")
        tk.Label(brand, text="抖音续火花", bg=CARD, fg=TEXT,
                 font=(FONT, 15, "bold")).pack(side="left")
        tk.Label(brand, text=" 网页版私信 · 本地运行", bg=CARD, fg=MUTED,
                 font=(FONT, 8)).pack(side="left", pady=(7, 0))
        self.var_status = tk.StringVar(value="就绪")
        self.lbl_status = tk.Label(brand, textvariable=self.var_status, bg="#eaf7f0", fg="#00a56a",
                                   font=(FONT, 8), padx=10, pady=2)
        self.lbl_status.pack(side="left", padx=(12, 0))

        act = tk.Frame(bar, bg=CARD)
        act.pack(side="right")
        self.btn_login = _button(act, "登录 / 检测登录", self._login, "primary")
        self.btn_login.pack(side="right", padx=(8, 0))
        self.btn_run = _button(act, "立即执行（全部）", lambda: self._run_now(False), "dark")
        self.btn_run.pack(side="right", padx=(8, 0))
        self.btn_save = _button(act, "保存设置", self._save_settings)
        self.btn_save.pack(side="right")

        # ---------------- 登录失效横幅（默认隐藏，出现时插在顶栏下面） ----------------
        self.banner = tk.Frame(self.root, bg="#b3261e")
        self.banner_text = tk.Label(self.banner, text="", bg="#b3261e", fg="#ffffff",
                                    font=(FONT, 9, "bold"), anchor="w", justify="left")
        self.banner_text.pack(side="left", padx=14, pady=8, fill="x", expand=True)
        _button(self.banner, "去登录", self._login, "primary").pack(
            side="right", padx=(8, 12), pady=6)
        _button(self.banner, "知道了", self._hide_login_banner).pack(
            side="right", padx=(0, 4), pady=6)

        tk.Frame(self.root, bg=BORDER, height=1).pack(fill="x")

        # ---------------- 主体：左配置 / 右日志 ----------------
        main = tk.Frame(self.root, bg=BG)
        main.pack(fill="both", expand=True, padx=14, pady=12)
        main.rowconfigure(0, weight=1)
        main.columnconfigure(0, weight=3)
        main.columnconfigure(1, weight=2, minsize=430)

        left = tk.Frame(main, bg=BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        left.rowconfigure(0, weight=1)
        left.columnconfigure(0, weight=1)

        right = tk.Frame(main, bg=BG)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)

        self._build_friends(left)
        self._build_settings(left)
        self._build_stats(right)
        self._build_log(right)

    # ================= 左：好友名单 =================
    def _build_friends(self, parent):
        card = _card(parent)
        card.grid(row=0, column=0, sticky="nsew")
        head = _title(card, "好友名单", "昵称须与抖音内完全一致")
        head.pack(fill="x", padx=14, pady=(12, 8))
        tools = tk.Frame(head, bg=CARD)
        tools.pack(side="right")
        for text, cmd in (("全选", self._select_all), ("批量导入", self._import_friends),
                          ("启用/停用", self._toggle_friend), ("删除", self._delete_friend),
                          ("编辑", self._edit_friend), ("添加好友", self._add_friend)):            _button(tools, text, cmd).pack(side="right", padx=(6, 0))

        box = tk.Frame(card, bg=CARD)
        box.pack(fill="both", expand=True, padx=14)
        cols = ("name", "note", "enabled", "days", "last", "today")
        self.tree = ttk.Treeview(box, columns=cols, show="headings", selectmode="extended", height=6)
        headers = {"name": ("抖音昵称", 150), "note": ("备注", 100), "enabled": ("启用", 50),
                   "days": ("连续天数", 70), "last": ("最近发送", 110), "today": ("今日状态", 80)}
        for c in cols:
            self.tree.heading(c, text=headers[c][0])
            self.tree.column(c, width=headers[c][1], minwidth=44,
                             anchor="center" if c in ("enabled", "days", "today") else "w")
        self.tree.tag_configure("odd", background="#fbfbfd")
        self.tree.tag_configure("off", foreground="#a8afba")
        self.tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda e: self._edit_friend())

        foot = tk.Frame(card, bg=CARD)
        foot.pack(fill="x", padx=14, pady=10)
        self.lbl_list_hint = tk.Label(foot, text="双击一行可编辑 · Ctrl/Shift 多选", bg=CARD,
                                      fg=MUTED, font=(FONT, 8))
        self.lbl_list_hint.pack(side="left")
        self.btn_import = _button(foot, "从抖音导入会话", self._import_from_douyin)
        self.btn_import.pack(side="left", padx=(10, 0))
        self.btn_run_sel = _button(foot, "立即执行（选中）", lambda: self._run_now(True), "primary")
        self.btn_run_sel.pack(side="right")

    # ================= 左：运行设置 =================
    def _build_settings(self, parent):
        card = _card(parent)
        card.grid(row=1, column=0, sticky="ew", pady=(12, 0))
        _title(card, "运行设置", "改完点右上角「保存设置」").pack(fill="x", padx=14, pady=(12, 4))

        grid = tk.Frame(card, bg=CARD)
        grid.pack(fill="x", padx=14, pady=(6, 0))
        for i in range(3):
            grid.columnconfigure(i, weight=1, uniform="field")

        self.var_mode = tk.StringVar()
        self.var_ws = tk.StringVar()
        self.var_we = tk.StringVar()
        self.var_fixed = tk.StringVar()
        self.var_max = tk.StringVar()
        self.var_imin = tk.StringVar()
        self.var_imax = tk.StringVar()
        self.var_retry = tk.StringVar()
        self.var_retry_wait = tk.StringVar()
        self.var_skip = tk.BooleanVar()
        self.var_headless = tk.BooleanVar()
        self.var_alert = tk.BooleanVar()

        fields = [
            ("执行模式", "combo", self.var_mode, list(MODE_LABELS.keys())),
            ("窗口开始", "entry", self.var_ws, None),
            ("窗口结束", "entry", self.var_we, None),
            ("固定时刻", "entry", self.var_fixed, None),
            ("每日上限（人）", "entry", self.var_max, None),
            ("最小间隔（秒）", "entry", self.var_imin, None),
            ("最大间隔（秒）", "entry", self.var_imax, None),
            ("失败重试次数", "entry", self.var_retry, None),
            ("重试等待（秒）", "entry", self.var_retry_wait, None),
        ]
        for idx, (label, kind, var, values) in enumerate(fields):
            r, c = divmod(idx, 3)
            cell = tk.Frame(grid, bg=CARD)
            cell.grid(row=r, column=c, sticky="ew", padx=(0, 14), pady=(0, 6))
            tk.Label(cell, text=label, bg=CARD, fg=MUTED, font=(FONT, 8), width=10,
                     anchor="w").pack(side="left")
            if kind == "combo":
                w = ttk.Combobox(cell, textvariable=var, values=values, state="readonly", width=8)
            else:
                w = ttk.Entry(cell, textvariable=var, width=8)
            w.pack(side="left", fill="x", expand=True)

        opts = tk.Frame(card, bg=CARD)
        opts.pack(fill="x", padx=14, pady=(0, 2))
        ttk.Checkbutton(opts, text="今日已发送过则跳过", variable=self.var_skip,
                        style="Card.TCheckbutton").pack(side="left")
        ttk.Checkbutton(opts, text="后台静默发送（不弹浏览器窗口）", variable=self.var_headless,
                        style="Card.TCheckbutton").pack(side="left", padx=(18, 0))
        ttk.Checkbutton(opts, text="登录失效时提醒", variable=self.var_alert,
                        style="Card.TCheckbutton").pack(side="left", padx=(18, 0))

        msg = tk.Frame(card, bg=CARD)
        msg.pack(fill="x", padx=14, pady=(10, 14))
        tk.Label(msg, text="发送文案（每行一条，随机选用）", bg=CARD, fg=MUTED,
                 font=(FONT, 8)).pack(anchor="w")
        self.txt_msg = tk.Text(msg, height=3, wrap="word", font=(FONT, 9), bg="#fbfbfd", fg=TEXT,
                               relief="flat", highlightthickness=1, highlightbackground=BORDER,
                               padx=8, pady=6, bd=0)
        self.txt_msg.pack(fill="x", pady=(4, 0))
        tk.Label(msg, text="支持变量 {date} {days} {emoji}", bg=CARD, fg=MUTED,
                 font=(FONT, 8)).pack(anchor="w", pady=(4, 0))

    # ================= 右：今日状态 =================
    def _build_stats(self, parent):
        card = _card(parent)
        card.grid(row=0, column=0, sticky="ew")
        _title(card, "今日状态").pack(fill="x", padx=14, pady=(12, 6))

        self.var_plan = tk.StringVar(value="今日计划：-")
        self.var_today = tk.StringVar(value="今日：-")
        self.var_stat_plan = tk.StringVar(value="待定")
        self.var_stat_state = tk.StringVar(value="待执行")
        self.var_stat_sent = tk.StringVar(value="0")
        self.var_stat_failed = tk.StringVar(value="0")

        row = tk.Frame(card, bg=CARD)
        row.pack(fill="x", padx=14, pady=(0, 8))
        tiles = [("计划时间", self.var_stat_plan, TEXT), ("状态", self.var_stat_state, ACCENT),
                 ("今日成功", self.var_stat_sent, "#00a56a"), ("今日失败", self.var_stat_failed, "#e5484d")]
        for idx, (cap, var, color) in enumerate(tiles):
            row.columnconfigure(idx, weight=1, uniform="stat")
            tile = tk.Frame(row, bg=CARD)
            tile.grid(row=0, column=idx, sticky="w")
            tk.Label(tile, textvariable=var, bg=CARD, fg=color,
                     font=(FONT, 14, "bold")).pack(anchor="w")
            tk.Label(tile, text=cap, bg=CARD, fg=MUTED, font=(FONT, 8)).pack(anchor="w")

        det = tk.Frame(card, bg="#fbfbfd", highlightbackground=BORDER, highlightthickness=1)
        det.pack(fill="x", padx=14, pady=(0, 12))
        for var in (self.var_plan, self.var_today):
            tk.Label(det, textvariable=var, bg="#fbfbfd", fg=MUTED, font=(FONT, 8),
                     anchor="w", justify="left").pack(fill="x", padx=10, pady=(3, 0))
        tk.Frame(det, bg="#fbfbfd", height=3).pack()

    # ================= 右：运行日志 =================
    def _build_log(self, parent):
        card = _card(parent)
        card.grid(row=1, column=0, sticky="nsew", pady=(12, 0))
        head = _title(card, "运行日志", "最新进度在最后一行，出错标红")
        head.pack(fill="x", padx=14, pady=(12, 8))
        tools = tk.Frame(head, bg=CARD)
        tools.pack(side="right")
        _button(tools, "打开日志目录", lambda: self._open_dir(self.base / "logs")).pack(side="right")
        _button(tools, "清空", self._clear_log).pack(side="right", padx=(0, 6))

        box = tk.Frame(card, bg=LOG_BG, highlightbackground=BORDER, highlightthickness=1)
        box.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.txt_log = tk.Text(box, height=16, wrap="word", font=("Consolas", 9), bg=LOG_BG,
                               fg=LOG_FG, insertbackground=LOG_FG, relief="flat", bd=0,
                               padx=10, pady=8, selectbackground="#2f6fed",
                               selectforeground="#ffffff", exportselection=False)
        self.txt_log.pack(side="left", fill="both", expand=True)
        lsb = ttk.Scrollbar(box, orient="vertical", command=self.txt_log.yview)
        self.txt_log.configure(yscrollcommand=lsb.set)
        lsb.pack(side="right", fill="y")
        self.txt_log.tag_configure("ERROR", foreground="#ff7b81")
        self.txt_log.tag_configure("WARN", foreground="#ffcd6b")
        self.txt_log.tag_configure("STEP", foreground="#7fc7ff")
        self.txt_log.tag_configure("INFO", foreground=LOG_FG)
        self.txt_log.tag_configure("sel", background="#2f6fed", foreground="#ffffff")
        self.txt_log.bind("<Key>", self._log_key)
        self.txt_log.bind("<Control-c>", self._log_copy_sel_event)
        self.txt_log.bind("<Control-C>", self._log_copy_sel_event)
        self.txt_log.bind("<Control-a>", self._log_select_all_event)
        self.txt_log.bind("<Control-A>", self._log_select_all_event)
        self.txt_log.bind("<Button-3>", self._log_menu)
        self.txt_log.bind("<Button-1>", self._log_click_focus)
        self._log_menu_widget = None


    # ================= 设置读写 =================
    def _load_settings(self):
        s = self.cfg["schedule"]
        m = self.cfg["message"]
        e = self.cfg["engine"]
        self.var_mode.set(MODE_REVERSE.get(s.get("mode", "window"), "窗口内随机"))
        self.var_ws.set(s.get("window_start", "08:30"))
        self.var_we.set(s.get("window_end", "23:00"))
        self.var_fixed.set(s.get("fixed_time", "09:30"))
        self.var_max.set(str(s.get("max_per_day", 20)))
        self.var_imin.set(str(s.get("min_interval_sec", 6)))
        self.var_imax.set(str(s.get("max_interval_sec", 14)))
        self.var_retry.set(str(s.get("retry_times", 2)))
        self.var_retry_wait.set(str(s.get("retry_delay_sec", 90)))
        self.var_skip.set(bool(s.get("skip_if_sent", True)))
        self.var_headless.set(bool(self.cfg["account"].get("headless", False)))
        self.var_alert.set(bool((self.cfg.get("notify") or {}).get("login_expired", True)))
        self.txt_msg.delete("1.0", "end")
        self.txt_msg.insert("1.0", "\n".join(m.get("templates", [])))

    def _save_settings(self, silent=False):
        from .config import hhmm_to_minutes
        errors = []
        s = self.cfg["schedule"]
        for label, var in (("窗口开始", self.var_ws), ("窗口结束", self.var_we), ("固定时刻", self.var_fixed)):
            try:
                hhmm_to_minutes(var.get().strip(), -1)
                if hhmm_to_minutes(var.get().strip(), -1) < 0:
                    raise ValueError
            except Exception:
                errors.append(label)
        if errors:
            messagebox.showerror("格式不正确", "时间格式应为 HH:MM，例如 09:30：%s" % "、".join(errors))
            return False

        old_mode = s.get("mode")
        old_ws, old_we, old_fixed = s.get("window_start"), s.get("window_end"), s.get("fixed_time")
        s["mode"] = MODE_LABELS.get(self.var_mode.get(), "window")
        s["window_start"] = self.var_ws.get().strip()
        s["window_end"] = self.var_we.get().strip()
        s["fixed_time"] = self.var_fixed.get().strip()
        for key, var, lo, hi in (("max_per_day", self.var_max, 1, 200),
                                 ("min_interval_sec", self.var_imin, 2, 3600),
                                 ("max_interval_sec", self.var_imax, 3, 3600),
                                 ("retry_times", self.var_retry, 0, 5),
                                 ("retry_delay_sec", self.var_retry_wait, 5, 3600)):
            try:
                s[key] = max(lo, min(hi, int(float(var.get().strip()))))
            except Exception:
                messagebox.showerror("数值不正确", "%s 需要填写数字" % key)
                return False
        if s["max_interval_sec"] <= s["min_interval_sec"]:
            s["max_interval_sec"] = s["min_interval_sec"] + 5
        s["skip_if_sent"] = bool(self.var_skip.get())
        self.cfg["account"]["headless"] = bool(self.var_headless.get())
        self.cfg.setdefault("notify", {})["login_expired"] = bool(self.var_alert.get())

        templates = [line.strip() for line in self.txt_msg.get("1.0", "end").splitlines() if line.strip()]
        self.cfg["message"]["templates"] = templates or ["来啦，续个火花～"]

        save_config(self.base / "config.json", self.cfg)
        self._load_settings()

        changed = (old_mode != s["mode"] or old_ws != s["window_start"] or old_we != s["window_end"]
                   or old_fixed != s["fixed_time"])
        if changed:
            run = self.store.run_info()
            if str(run.get("status") or "") not in ("done", "running"):
                self.store.state["runs"].get(datetime.now().date().isoformat(), {}).pop("planned", None)
                self.store.save()
                self.logger.info("设置已更新，今日计划时间将按新设置重新生成")
        if not silent:
            self.logger.info("设置已保存")
            self._refresh_status()
        return True

    # ================= 好友管理 =================
    def refresh(self):
        try:
            self.tree.delete(*self.tree.get_children())
        except Exception:
            pass
        today = datetime.now().date().isoformat()
        for idx, f in enumerate(self.cfg.get("friends", [])):
            fs = self.store.friend_state(f.get("id"))
            sent = fs.get("last_sent_date")
            if sent == today:
                state = "已发送"
            elif not f.get("enabled", True):
                state = "已停用"
            else:
                state = "待发送"
            tags = ["odd"] if idx % 2 else []
            if not f.get("enabled", True):
                tags.append("off")
            self.tree.insert("", "end", iid=f.get("id"), tags=tags, values=(
                f.get("name", ""), f.get("note", ""), "是" if f.get("enabled", True) else "否",
                str(fs.get("days", 0) or 0), sent or "-", state))
        self._refresh_status()
        try:
            if not self.cfg.get("friends"):
                self.lbl_list_hint.configure(
                    text="名单为空：点「从抖音导入会话」直接勾选，或点「添加好友」手输昵称",
                    fg=ACCENT)
            else:
                self.lbl_list_hint.configure(text="双击一行可编辑 · Ctrl/Shift 多选", fg=MUTED)
        except Exception:
            pass

    def _selected_ids(self):
        return list(self.tree.selection())

    def _select_all(self):
        """一键选中列表里所有启用中的好友（便于“一键续火花”）。"""
        self.tree.selection_set([f["id"] for f in self.cfg.get("friends", []) if f.get("enabled")])

    def _add_friend(self):
        self._friend_dialog()

    def _edit_friend(self):
        ids = self._selected_ids()
        if len(ids) != 1:
            messagebox.showinfo("提示", "请先选中一位好友")
            return
        friend = next((f for f in self.cfg["friends"] if f.get("id") == ids[0]), None)
        if friend:
            self._friend_dialog(friend)

    def _delete_friend(self):
        ids = self._selected_ids()
        if not ids:
            return
        names = [f["name"] for f in self.cfg["friends"] if f.get("id") in ids]
        if not messagebox.askyesno("删除确认", "确定从名单中删除：%s ？" % "、".join(names)):
            return
        self.cfg["friends"] = [f for f in self.cfg["friends"] if f.get("id") not in ids]
        save_config(self.base / "config.json", self.cfg)
        self.refresh()

    def _toggle_friend(self):
        ids = self._selected_ids()
        if not ids:
            return
        for f in self.cfg["friends"]:
            if f.get("id") in ids:
                f["enabled"] = not f.get("enabled", True)
        save_config(self.base / "config.json", self.cfg)
        self.refresh()

    def _friend_dialog(self, friend=None):
        top = tk.Toplevel(self.root)
        top.title("编辑好友" if friend else "添加好友")
        top.transient(self.root)
        top.grab_set()
        top.geometry("420x220")
        frm = ttk.Frame(top, padding=14)
        frm.pack(fill="both", expand=True)

        ttk.Label(frm, text="抖音昵称（必须与对方昵称完全一致）").grid(row=0, column=0, sticky="w")
        var_name = tk.StringVar(value=(friend or {}).get("name", ""))
        ttk.Entry(frm, textvariable=var_name, width=32).grid(row=1, column=0, columnspan=2, sticky="ew", pady=(2, 8))
        ttk.Label(frm, text="备注（仅本地显示）").grid(row=2, column=0, sticky="w")
        var_note = tk.StringVar(value=(friend or {}).get("note", ""))
        ttk.Entry(frm, textvariable=var_note, width=32).grid(row=3, column=0, columnspan=2, sticky="ew", pady=(2, 8))
        var_enabled = tk.BooleanVar(value=(friend or {}).get("enabled", True))
        ttk.Checkbutton(frm, text="加入每日自动发送", variable=var_enabled).grid(row=4, column=0, sticky="w")
        frm.columnconfigure(0, weight=1)

        def ok():
            name = var_name.get().strip()
            if not name:
                messagebox.showerror("提示", "昵称不能为空", parent=top)
                return
            if friend:
                friend["name"] = name
                friend["note"] = var_note.get().strip()
                friend["enabled"] = bool(var_enabled.get())
            else:
                import uuid
                self.cfg["friends"].append({"id": uuid.uuid4().hex[:10], "name": name,
                                            "note": var_note.get().strip(),
                                            "enabled": bool(var_enabled.get())})
            ensure_friend_ids(self.cfg["friends"])
            save_config(self.base / "config.json", self.cfg)
            top.destroy()
            self.refresh()

        ttk.Button(frm, text="确定", command=ok).grid(row=5, column=0, sticky="e", pady=(10, 0))
        ttk.Button(frm, text="取消", command=top.destroy).grid(row=5, column=1, sticky="w", pady=(10, 0))

    def _import_friends(self):
        path = filedialog.askopenfilename(title="选择好友名单文件（每行一个昵称）",
                                          filetypes=[("文本文件", "*.txt"), ("所有文件", "*.*")])
        if not path:
            return
        import uuid
        names = []
        try:
            for line in Path(path).read_text(encoding="utf-8-sig", errors="ignore").splitlines():
                n = line.strip().split("\t")[0].strip()
                if n:
                    names.append(n)
        except Exception as exc:
            messagebox.showerror("读取失败", str(exc))
            return
        existing = {f.get("name") for f in self.cfg["friends"]}
        added = 0
        for n in names:
            if n in existing:
                continue
            self.cfg["friends"].append({"id": uuid.uuid4().hex[:10], "name": n, "note": "", "enabled": True})
            existing.add(n)
            added += 1
        save_config(self.base / "config.json", self.cfg)
        self.refresh()
        messagebox.showinfo("导入完成", "新增 %d 位好友，跳过重复 %d 位" % (added, len(names) - added))

    # ================= 从抖音导入会话 =================
    def _import_from_douyin(self):
        if not self._acquire("读取会话"):
            return
        self.logger.step("正在打开抖音私信页读取会话列表（会滚动加载全部会话，约 15～30 秒）…")
        self._spawn(self._import_worker)

    def _import_worker(self):
        engine = DouyinEngine(self.cfg, self.logger, self.base)
        try:
            engine.start(headless=True)
            engine.goto_chat()
            if not engine.is_logged_in():
                self.q.put(("import_error", "还没登录：请先点「登录 / 检测登录」扫码，再读取会话"))
                return
            if not engine.wait_chat_ready(25):
                self.q.put(("import_error", "会话列表没加载出来，请再点一次；若反复出现先点「登录 / 检测登录」确认能看到会话"))
                return
            items = engine.list_conversations()
            self.logger.info("读取到 %d 个会话" % len(items))
            self.q.put(("import_list", items))
        except Exception as exc:
            self.logger.error("读取会话失败：%s" % exc)
            self.q.put(("import_error", "读取失败：%s" % exc))
        finally:
            engine.close()

    def _show_import_dialog(self, items):
        if not items:
            messagebox.showinfo("提示", "抖音会话列表是空的（可能还没和任何人聊过）")
            return

        existing = {f.get("name") for f in self.cfg.get("friends", [])}
        picked = set()

        top = tk.Toplevel(self.root)
        top.title("从抖音导入好友")
        top.transient(self.root)
        top.grab_set()
        top.geometry("620x660")
        top.configure(bg=BG)

        head = tk.Frame(top, bg=BG)
        head.pack(fill="x", padx=16, pady=(14, 8))
        tk.Label(head, text="点一行即可勾选，勾上的人会被加进好友名单", bg=BG, fg=TEXT,
                 font=(FONT, 10, "bold")).pack(anchor="w")
        tk.Label(head, text="昵称取自抖音会话列表，导入后保持原样，无需手工抄表情",
                 bg=BG, fg=MUTED, font=(FONT, 8)).pack(anchor="w", pady=(2, 0))

        bar = tk.Frame(top, bg=BG)
        bar.pack(fill="x", padx=16, pady=(0, 8))
        var_filter = tk.StringVar()
        tk.Label(bar, text="筛选", bg=BG, fg=MUTED, font=(FONT, 8)).pack(side="left")
        ent = tk.Entry(bar, textvariable=var_filter, width=24, relief="flat",
                       highlightbackground=BORDER, highlightthickness=1)
        ent.pack(side="left", padx=(6, 10), ipady=3)
        var_count = tk.StringVar(value="")
        tk.Label(bar, textvariable=var_count, bg=BG, fg=MUTED, font=(FONT, 8)).pack(side="right")

        box = tk.Frame(top, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        box.pack(fill="both", expand=True, padx=16)
        cols = ("pick", "name", "streak", "extra")
        tree = ttk.Treeview(box, columns=cols, show="headings", selectmode="none", height=14)
        for c, (txt, w, anchor) in {"pick": ("选", 44, "center"), "name": ("抖音昵称", 250, "w"),
                                    "streak": ("火花天数", 90, "center"),
                                    "extra": ("最近消息", 130, "w")}.items():
            tree.heading(c, text=txt)
            tree.column(c, width=w, anchor=anchor)
        tree.tag_configure("odd", background="#fbfbfd")
        tree.tag_configure("added", foreground="#a8afba")
        tree.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(box, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")

        def render(*_):
            tree.delete(*tree.get_children())
            q = var_filter.get().strip()
            rows = [it for it in items if (not q or q in it["name"])]
            for idx, it in enumerate(rows):
                name = it["name"]
                extra = "已在名单" if name in existing else (it["time"] or "")
                tags = []
                if idx % 2:
                    tags.append("odd")
                if name in existing:
                    tags.append("added")
                tree.insert("", "end", iid=name, tags=tags, values=(
                    "☑" if name in picked else "☐", name, it["streak"] or "-", extra))
            var_count.set("共 %d 个会话 · 已勾选 %d 个" % (len(rows), len(picked)))

        def toggle(name):
            if name in picked:
                picked.discard(name)
            else:
                picked.add(name)
            try:
                tree.set(name, "pick", "☑" if name in picked else "☐")
            except Exception:
                pass
            btn_add.configure(text="添加选中（%d）" % len(picked))
            var_count.set("共 %d 个会话 · 已勾选 %d 个" % (len(tree.get_children()), len(picked)))

        def on_click(event):
            row = tree.identify_row(event.y)
            if row:
                toggle(row)

        tree.bind("<Button-1>", on_click)
        var_filter.trace_add("write", lambda *_: render())
        render()

        foot = tk.Frame(top, bg=BG)
        foot.pack(fill="x", padx=16, pady=12)

        def pick_all():
            for it in items:
                if it["name"] not in existing:
                    picked.add(it["name"])
            render()
            btn_add.configure(text="添加选中（%d）" % len(picked))

        def clear_all():
            picked.clear()
            render()
            btn_add.configure(text="添加选中（0）")

        def do_add():
            added = 0
            for name in list(picked):
                if name in existing:
                    continue
                self.cfg["friends"].append({"id": uuid.uuid4().hex[:10], "name": name,
                                            "note": "", "enabled": True})
                existing.add(name)
                added += 1
            ensure_friend_ids(self.cfg["friends"])
            save_config(self.base / "config.json", self.cfg)
            self.refresh()
            self.logger.info("已从抖音导入 %d 位好友（名单共 %d 人）" % (added, len(self.cfg["friends"])))
            top.destroy()
            if added:
                messagebox.showinfo("导入完成", "已添加 %d 位好友，现在可以勾选他们并「立即执行（选中）」。" % added)
            else:
                messagebox.showinfo("提示", "勾选的人都已经在名单里了")

        _button(foot, "全部未加", pick_all).pack(side="left", padx=(0, 6))
        _button(foot, "清空勾选", clear_all).pack(side="left")
        _button(foot, "取消", top.destroy).pack(side="right")
        btn_add = _button(foot, "添加选中（0）", do_add, "primary")
        btn_add.pack(side="right", padx=(0, 8))

    # ================= 执行 =================
    def _acquire(self, owner: str) -> bool:
        with self._busy_lock:
            if self._busy:
                messagebox.showinfo("正在运行", "当前已有任务在执行，请等它结束。")
                return False
            self._busy = True
        self.var_status.set("运行中（%s）" % owner)
        try:
            self.lbl_status.configure(bg="#ffe8ee", fg=ACCENT)
        except Exception:
            pass
        self.btn_run.configure(state="disabled")
        self.btn_login.configure(state="disabled")
        try:
            self.btn_import.configure(state="disabled")
            self.btn_run_sel.configure(state="disabled")
        except Exception:
            pass
        return True

    def _release(self):
        with self._busy_lock:
            self._busy = False
        self.btn_run.configure(state="normal")
        self.btn_login.configure(state="normal")
        try:
            self.btn_import.configure(state="normal")
            self.btn_run_sel.configure(state="normal")
        except Exception:
            pass
        try:
            self.lbl_status.configure(bg="#eaf7f0", fg="#00a56a")
        except Exception:
            pass
        self.q.put(("refresh", None))
        self.var_status.set("就绪")

    def _spawn(self, fn, *args):
        def wrapper():
            try:
                fn(*args)
            except Exception as exc:
                self.logger.error("任务异常：%s" % exc)
            finally:
                self.q.put(("finished", None))   # 界面更新回到主线程做
        threading.Thread(target=wrapper, daemon=True).start()

    def _login(self):
        if not self._acquire("登录检测"):
            return
        self._spawn(self._login_worker)

    def _login_worker(self):
        engine = DouyinEngine(self.cfg, self.logger, self.base)
        try:
            engine.start(headless=False)
            engine.goto_chat()
            if engine.is_logged_in():
                self.logger.info("当前已登录，登录态正常")
            else:
                engine.wait_login()
                self.logger.info("登录完成，可以开始自动续火花")
            try:
                self.store.clear_login_expired()
            except Exception:
                pass
            self.q.put(("login_ok", None))
            check = engine.selfcheck()
            if check.get("ready"):
                self.logger.info("页面自检通过：可见会话 %d 条" % check.get("conversations", 0))
            else:
                self.logger.warn("页面自检时私信列表还没加载出来（抖音加载较慢），发送前会自动重试；"
                                 "若反复出现，请关掉浏览器窗口后再点一次登录")
        except LoginRequired as exc:
            self.logger.error(str(exc))
        except Exception as exc:
            self.logger.error("登录检测失败：%s" % exc)
        finally:
            engine.close()

    def _run_now(self, only_selected: bool, source: str = "manual", force: bool = False):
        only_ids = self._selected_ids() if only_selected else []
        if only_selected and not only_ids:
            messagebox.showinfo("提示", "请先在列表里选中好友")
            return
        if not self._save_settings(silent=True):
            return
        if not self.cfg.get("friends"):
            messagebox.showinfo("提示", "名单为空，请先添加好友")
            return
        if not self._acquire("立即执行"):
            return
        self.store.touch_run(status="running")
        self._spawn(self._run_worker, only_ids, force, source)

    def _run_worker(self, only_ids, force, source):
        if self.cfg["account"].get("headless", True):
            self.logger.info("浏览器在后台启动（静默模式，不会弹窗口），约 10～20 秒")
        else:
            self.logger.info("浏览器将以可见窗口启动（可在设置里勾「后台静默发送」关掉弹窗）")
        summary = run_batch(self.base, self.cfg, self.store, self.logger,
                            only_ids=only_ids, force=force, headless=None)
        run = self.store.run_info()
        status = "failed" if (summary["failed"] or summary["login_required"]
                              or summary.get("structure_error")) else "done"
        if summary.get("structure_error"):
            self.logger.error("页面结构变化导致本轮中止：请运行 tools\\probe.py --visible 并把输出发给开发者")
        if summary["login_required"]:
            self.logger.error("本轮因登录态失效未执行，请点击「登录 / 检测登录」重新扫码")
            try:
                info = self.store.mark_login_expired(reason="本轮登录态失效，未发送任何消息",
                                                     source=source or "手动")
            except Exception:
                info = {"ever_sent": True}
            self.q.put(("login_expired", info))
        self.store.touch_run(status=status, finished=datetime.now().strftime("%H:%M:%S"))
        self.logger.step("本轮结束：成功 %d 人，失败 %d 人，跳过 %d 人" % (
            len(summary["sent"]), len(summary["failed"]), len(summary["skipped"])))

    def _on_due(self, planned):
        """调度器到点回调（在调度线程里）——只投递事件，界面与执行都在主线程处理。"""
        self.q.put(("due", planned))

    def _handle_due(self, planned):
        if not [f for f in self.cfg.get("friends", []) if f.get("enabled", True)]:
            self.logger.warn("到点但没有启用中的好友，本轮跳过（先添加好友并勾选启用）")
            self.store.touch_run(status="done")
            return
        if not self._acquire("定时执行"):
            self.logger.warn("到点但已有任务在执行，本轮跳过")
            self.store.touch_run(status="failed")
            return
        self.store.touch_run(status="running")
        self._spawn(self._run_worker, [], False, "schedule")

    # ================= 登录失效提醒 =================
    def _show_login_banner(self, text: str):
        self.banner_text.config(text=text)
        if not self.banner.winfo_ismapped():
            self.banner.pack(fill="x", after=self.header)

    def _hide_login_banner(self):
        self.banner.pack_forget()

    def _check_login_alert(self):
        """启动时若状态里还挂着「登录失效」，直接把横幅拉出来。"""
        try:
            info = self.store.login_expired_info()
        except Exception:
            info = None
        if not info:
            return
        ts = info.get("ts") or "上次执行"
        if info.get("ever_sent"):
            text = "⚠ 上次自动执行时登录已过期，没有发出任何消息（%s）· 请点「去登录」重新扫码" % ts
        else:
            text = "⚠ 上次自动执行时还没登录抖音（%s）· 请点「去登录」扫码" % ts
        self._show_login_banner(text)

    def _on_login_expired(self, info: dict):
        """worker 线程只投递事件，横幅/弹窗都在主线程做。"""
        ever = bool(info.get("ever_sent", True))
        if ever:
            text = "⚠ 登录已过期：本轮没有发出任何消息，火花可能中断 · 请点「去登录」重新扫码"
        else:
            text = "⚠ 还没登录抖音：本轮没有发出任何消息 · 请点「去登录」扫码"
        self._show_login_banner(text)
        try:
            from .notify import beep
            beep()
        except Exception:
            pass
        if not bool((self.cfg.get("notify") or {}).get("login_expired", True)):
            return
        key = datetime.now().strftime("%Y-%m-%d")
        if getattr(self, "_alert_date", "") == key:
            return           # 同一天只弹一次，避免每轮定时都糊一脸
        self._alert_date = key
        from .notify import login_expired_text
        try:
            sent_today = int(self.store.run_info().get("sent", 0) or 0)
        except Exception:
            sent_today = 0
        title, body = login_expired_text(ever, sent_today)
        messagebox.showwarning(title, body + "\n\n（本次提醒每天只弹一次，横幅会一直保留到登录成功）")

    # ================= 状态刷新 =================
    def _refresh_status(self):
        run = self.store.run_info()
        sent = int(run.get("sent", 0))
        failed = int(run.get("failed", 0))
        total = len([f for f in self.cfg.get("friends", []) if f.get("enabled", True)])
        planned = run.get("planned")
        status = str(run.get("status") or "-")
        self.var_today.set("今日：成功 %d / 失败 %d ｜ 名单启用 %d 人" % (sent, failed, total))
        if planned:
            self.var_plan.set("今日计划：%s ｜ 状态：%s" % (planned, status))
        else:
            self.var_plan.set("今日计划：未安排 ｜ 状态：%s" % status)
        self.var_stat_plan.set(planned or "待定")
        self.var_stat_sent.set(str(sent))
        self.var_stat_failed.set(str(failed))
        if status == "running":
            self.var_stat_state.set("发送中")
        elif status == "done":
            self.var_stat_state.set("已完成")
        elif status == "failed":
            self.var_stat_state.set("有失败")
        else:
            self.var_stat_state.set("待执行" if planned else "空闲")
        if self._busy:
            return
        self.var_status.set("就绪")

    def _tick(self):
        self._refresh_status()
        self.root.after(5000, self._tick)

    # ================= 日志 =================
    def _log_sink(self, level, line):
        self.q.put(("log", (level, line)))

    def _drain(self):
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "log":
                    level, line = payload
                    self.txt_log.insert("end", line + "\n", level)
                    self.txt_log.see("end")
                    # 控制日志长度
                    if int(self.txt_log.index("end-1c").split(".")[0]) > 3000:
                        self.txt_log.delete("1.0", "500.0")
                elif kind == "refresh":
                    self.refresh()
                elif kind == "finished":
                    self._release()
                elif kind == "due":
                    self._handle_due(payload)
                elif kind == "login_expired":
                    self._on_login_expired(payload)
                elif kind == "login_ok":
                    self._hide_login_banner()
                elif kind == "import_list":
                    self._show_import_dialog(payload)
                elif kind == "import_error":
                    messagebox.showwarning("读取会话失败", payload)
        except queue.Empty:
            pass
        self.root.after(150, self._drain)

    def _clear_log(self):
        self.txt_log.delete("1.0", "end")

    # ---- 日志：可框选、可复制（但禁止键入，避免误改内容） ----
    _ALLOWED_KEYS = {
        "Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next",
        "Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R",
        "Caps_Lock", "Tab", "ISO_Left_Tab", "Escape",
    }

    def _log_click_focus(self, event):
        self.txt_log.focus_set()
        return None

    def _log_copy_sel_event(self, event=None):
        self._log_copy_selected()
        return "break"

    def _log_select_all_event(self, event=None):
        self.txt_log.tag_add("sel", "1.0", "end-1c")
        self.txt_log.mark_set("insert", "1.0")
        return "break"

    def _log_key(self, event):
        if event.state & 0x4:                    # Ctrl 组合键：只放行复制/全选
            if event.keysym.lower() in ("c", "a"):
                return None
            return "break"
        if event.keysym in self._ALLOWED_KEYS or event.keysym.startswith(("F", "KP_")):
            return None
        if event.state & 0x1 and event.keysym in ("Left", "Right", "Up", "Down", "Home", "End"):
            return None
        return "break"

    def _log_menu(self, event):
        menu = tk.Menu(self.root, tearoff=0, bg="#ffffff", fg=TEXT,
                       activebackground="#ffe3ea", activeforeground=TEXT, bd=0,
                       font=(FONT, 9))
        menu.add_command(label="复制选中内容", command=self._log_copy_selected)
        menu.add_command(label="复制全部日志", command=self._log_copy_all)
        menu.add_separator()
        menu.add_command(label="清空日志", command=self._clear_log)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        self._log_menu_widget = menu

    def _log_copy_selected(self):
        try:
            text = self.txt_log.get("sel.first", "sel.last")
        except tk.TclError:
            text = ""
        if not text:
            messagebox.showinfo("提示", "请先用鼠标拖选要复制的日志行")
            return
        self._to_clipboard(text)

    def _log_copy_all(self):
        self._to_clipboard(self.txt_log.get("1.0", "end-1c"))

    def _to_clipboard(self, text: str):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update_idletasks()
        self.logger.info("已复制到剪贴板（%d 字符）" % len(text))

    def _open_dir(self, path: Path):
        path.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(path))
        except Exception as exc:
            messagebox.showerror("打开失败", str(exc))

    def _on_close(self):
        try:
            if self._busy and not messagebox.askyesno("任务进行中", "当前正在执行任务，确定退出？"):
                return
            self.scheduler.stop()
        except Exception:
            pass
        self.root.destroy()


def launch(base_dir: Path, cfg: dict, store, logger) -> None:
    root = tk.Tk()
    app = SparkApp(root, base_dir, cfg, store, logger)
    logger.info("界面已就绪：① 点「登录 / 检测登录」扫码 ② 添加好友 ③ 全选 → 立即执行（选中）")
    root.mainloop()
