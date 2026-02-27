"""
IBKR → Discord Trade Forwarder — GUI Dashboard
Built with CustomTkinter for a modern, dark-theme professional look.
"""

import os
import sys
import threading
import logging
import datetime
import webbrowser
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
from PIL import Image, ImageTk

# Project imports
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from core.config import load_config, save_config
from core.trade_session import TradeSession

# ── Appearance ────────────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

# ── Colors ────────────────────────────────────────────────────────────────────
BG_DARK   = "#0d1117"
BG_PANEL  = "#161b22"
BG_CARD   = "#1c2128"
ACCENT    = "#58a6ff"
ACCENT2   = "#3fb950"
ACCENT3   = "#f85149"
TEXT_PRI  = "#e6edf3"
TEXT_SEC  = "#8b949e"
BORDER    = "#30363d"
SUCCESS   = "#2ea043"
DANGER    = "#da3633"
WARNING   = "#e3b341"


# ── Logging setup ─────────────────────────────────────────────────────────────
class TextHandler(logging.Handler):
    """Logging handler that appends to a CTkTextbox."""
    def __init__(self, textbox: ctk.CTkTextbox):
        super().__init__()
        self.textbox = textbox

    def emit(self, record):
        msg = self.format(record)
        try:
            self.textbox.configure(state="normal")
            self.textbox.insert("end", msg + "\n")
            self.textbox.see("end")
            self.textbox.configure(state="disabled")
        except Exception:
            pass


# ─────────────────────────────────────────────────────────────────────────────
# Reusable widgets
# ─────────────────────────────────────────────────────────────────────────────

def make_label(parent, text, size=12, weight="normal", color=TEXT_PRI, **kw):
    return ctk.CTkLabel(
        parent, text=text,
        font=ctk.CTkFont(size=size, weight=weight),
        text_color=color, **kw
    )


def make_entry(parent, placeholder="", width=260, **kw):
    return ctk.CTkEntry(
        parent, placeholder_text=placeholder, width=width,
        fg_color=BG_DARK, border_color=BORDER,
        text_color=TEXT_PRI,
        placeholder_text_color=TEXT_SEC, **kw
    )


def make_switch(parent, text="", **kw):
    return ctk.CTkSwitch(
        parent, text=text,
        button_color=ACCENT, progress_color=ACCENT,
        text_color=TEXT_PRI, **kw
    )


def make_btn(parent, text, command=None, color=ACCENT, width=120, **kw):
    return ctk.CTkButton(
        parent, text=text, command=command,
        fg_color=color, hover_color=BORDER,
        font=ctk.CTkFont(size=12, weight="bold"),
        width=width, **kw
    )


def divider(parent):
    return ctk.CTkFrame(parent, height=1, fg_color=BORDER)


# ─────────────────────────────────────────────────────────────────────────────
#  Status badge
# ─────────────────────────────────────────────────────────────────────────────

class StatusBadge(ctk.CTkFrame):
    def __init__(self, parent, label="Account A", **kw):
        super().__init__(parent, fg_color=BG_CARD, corner_radius=10, **kw)
        self.dot = ctk.CTkLabel(self, text="●", font=ctk.CTkFont(size=18),
                                text_color=TEXT_SEC)
        self.dot.pack(side="left", padx=(8, 4))
        self.lbl = ctk.CTkLabel(self, text=label,
                                font=ctk.CTkFont(size=13, weight="bold"),
                                text_color=TEXT_PRI)
        self.lbl.pack(side="left")
        self.status_lbl = ctk.CTkLabel(self, text="IDLE",
                                       font=ctk.CTkFont(size=11),
                                       text_color=TEXT_SEC)
        self.status_lbl.pack(side="left", padx=6)

        self._fill_lbl = ctk.CTkLabel(self, text="Fills: 0",
                                      font=ctk.CTkFont(size=11),
                                      text_color=TEXT_SEC)
        self._fill_lbl.pack(side="right", padx=8)

    def set_status(self, status: str):
        status = status.split(":")[0].lower()
        color_map = {
            "connected": ACCENT2,
            "connecting": WARNING,
            "reconnecting": WARNING,
            "disconnected": DANGER,
            "idle": TEXT_SEC,
            "error": DANGER,
            "failed_auth": DANGER,
        }
        text_map = {
            "connected": "LIVE",
            "connecting": "CONNECTING…",
            "reconnecting": "RECONNECTING…",
            "disconnected": "DISCONNECTED",
            "idle": "IDLE",
            "error": "ERROR",
            "failed_auth": "AUTH FAILED",
        }
        c = color_map.get(status, TEXT_SEC)
        t = text_map.get(status, status.upper())
        self.dot.configure(text_color=c)
        self.status_lbl.configure(text=t, text_color=c)

    def set_fills(self, n: int, sent: int):
        self._fill_lbl.configure(
            text=f"Fills: {n}  ✅ Sent: {sent}",
            text_color=ACCENT2 if sent > 0 else TEXT_SEC,
        )


# ─────────────────────────────────────────────────────────────────────────────
#  Account config tab content
# ─────────────────────────────────────────────────────────────────────────────

class AccountConfigFrame(ctk.CTkScrollableFrame):
    """Full configuration panel for one account."""

    def __init__(self, parent, account_key: str, cfg: dict, **kw):
        super().__init__(parent, fg_color=BG_PANEL, **kw)
        self.account_key = account_key
        self._build(cfg)

    def _section(self, title: str):
        f = ctk.CTkFrame(self, fg_color="transparent")
        f.pack(fill="x", padx=10, pady=(14, 4))
        make_label(f, title, size=13, weight="bold", color=ACCENT).pack(anchor="w")
        divider(self).pack(fill="x", padx=10, pady=2)
        return f

    def _row(self, parent, label: str, widget):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=3)
        make_label(row, label, size=12, color=TEXT_SEC, width=160).pack(
            side="left", padx=(0, 8))
        widget.pack(side="left", fill="x", expand=True)
        return row

    def _build(self, cfg: dict):
        ibkr = cfg.get("ibkr", {})
        disc = cfg.get("discord", {})
        fmt  = cfg.get("message_format", {})

        # ── IBKR Connection ──────────────────────────────────────────────
        self._section("🔌  IBKR Connection")
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="x", padx=10)

        self.e_host = make_entry(body, placeholder="127.0.0.1")
        self.e_host.insert(0, ibkr.get("host", "127.0.0.1"))
        self._row(body, "Host / IP", self.e_host)

        self.e_port = make_entry(body, placeholder="7497", width=120)
        self.e_port.insert(0, str(ibkr.get("port", 7497)))
        self._row(body, "Port", self.e_port)

        port_hint = ctk.CTkFrame(body, fg_color="transparent")
        port_hint.pack(fill="x", padx=10, pady=(0, 2))
        make_label(port_hint,
                   "TWS Live:7496  TWS Paper:7497  IB GW Live:4001  IB GW Paper:4002",
                   size=10, color=TEXT_SEC).pack(anchor="w")

        self.e_client_id = make_entry(body, placeholder="1", width=120)
        self.e_client_id.insert(0, str(ibkr.get("client_id", 1)))
        self._row(body, "Client ID", self.e_client_id)

        self.e_account_id = make_entry(body, placeholder="(auto-detect)")
        self.e_account_id.insert(0, ibkr.get("account_id", ""))
        self._row(body, "Account ID (opt.)", self.e_account_id)

        # ── Discord ──────────────────────────────────────────────────────
        self._section("💬  Discord Webhook")
        dbody = ctk.CTkFrame(self, fg_color="transparent")
        dbody.pack(fill="x", padx=10)

        self.e_webhook = make_entry(dbody,
                                    placeholder="https://discord.com/api/webhooks/…",
                                    width=420)
        self.e_webhook.insert(0, disc.get("webhook_url", ""))
        self._row(dbody, "Webhook URL", self.e_webhook)

        self.e_bot_name = make_entry(dbody, placeholder="IBKR Trade Bot")
        self.e_bot_name.insert(0, disc.get("bot_name", "IBKR Trade Bot"))
        self._row(dbody, "Bot Name", self.e_bot_name)

        self.e_avatar = make_entry(dbody, placeholder="https://…/avatar.png (optional)")
        self.e_avatar.insert(0, disc.get("avatar_url", ""))
        self._row(dbody, "Avatar URL", self.e_avatar)

        # ── Message Format ────────────────────────────────────────────────
        self._section("✏️  Message Format")
        mbody = ctk.CTkFrame(self, fg_color="transparent")
        mbody.pack(fill="x", padx=10)

        self.e_entry_title = make_entry(mbody, placeholder="📈 New Trade Executed")
        self.e_entry_title.insert(0, fmt.get("entry_title", "📈 New Trade Executed"))
        self._row(mbody, "Message Title", self.e_entry_title)

        self.e_footer = make_entry(mbody, placeholder="IBKR Trade Forwarder")
        self.e_footer.insert(0, fmt.get("footer_text", "IBKR Trade Forwarder"))
        self._row(mbody, "Footer Text", self.e_footer)

        # Embed style toggle
        self.sw_embed = make_switch(mbody, text="Use Discord Embed Style")
        if fmt.get("embed_style", True):
            self.sw_embed.select()
        self._row(mbody, "Style", self.sw_embed)

        # Fields to show
        self._section("📋  Fields to Display")
        fbody = ctk.CTkFrame(self, fg_color="transparent")
        fbody.pack(fill="x", padx=10)

        self.sw_pnl = make_switch(fbody, text="Show Realized P&L")
        if fmt.get("show_pnl", True): self.sw_pnl.select()
        self._row(fbody, "", self.sw_pnl)

        self.sw_avg = make_switch(fbody, text="Show Avg Price")
        if fmt.get("show_avg_price", True): self.sw_avg.select()
        self._row(fbody, "", self.sw_avg)

        self.sw_orderid = make_switch(fbody, text="Show Order ID")
        if fmt.get("show_order_id", True): self.sw_orderid.select()
        self._row(fbody, "", self.sw_orderid)

        self.sw_account = make_switch(fbody, text="Show Account (hidden/spoiler)")
        if fmt.get("show_account", False): self.sw_account.select()
        self._row(fbody, "", self.sw_account)

    def get_config(self) -> dict:
        """Read all widgets and return config dict."""
        return {
            "ibkr": {
                "host": self.e_host.get().strip() or "127.0.0.1",
                "port": int(self.e_port.get().strip() or 7497),
                "client_id": int(self.e_client_id.get().strip() or 1),
                "account_id": self.e_account_id.get().strip(),
            },
            "discord": {
                "webhook_url": self.e_webhook.get().strip(),
                "bot_name": self.e_bot_name.get().strip() or "IBKR Trade Bot",
                "avatar_url": self.e_avatar.get().strip(),
            },
            "message_format": {
                "embed_style": bool(self.sw_embed.get()),
                "entry_title": self.e_entry_title.get().strip() or "📈 Trade Executed",
                "exit_title": "📉 Trade Closed",
                "footer_text": self.e_footer.get().strip() or "IBKR Trade Forwarder",
                "show_pnl": bool(self.sw_pnl.get()),
                "show_avg_price": bool(self.sw_avg.get()),
                "show_order_id": bool(self.sw_orderid.get()),
                "show_account": bool(self.sw_account.get()),
                "entry_color": 3066993,
                "exit_color": 15548997,
            },
        }


# ─────────────────────────────────────────────────────────────────────────────
#  Main Dashboard
# ─────────────────────────────────────────────────────────────────────────────

class TradeDashboard:
    def __init__(self):
        self.config = load_config()
        self.sessions: dict[str, TradeSession] = {}

        self.root = ctk.CTk()
        self.root.title("IBKR → Discord Trade Forwarder")
        self.root.geometry("1060x760")
        self.root.minsize(900, 640)
        self.root.configure(fg_color=BG_DARK)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._badges: dict[str, StatusBadge] = {}
        self._log_boxes: dict[str, ctk.CTkTextbox] = {}
        self._account_frames: dict[str, AccountConfigFrame] = {}
        self._start_btns: dict[str, ctk.CTkButton] = {}
        self._stop_btns: dict[str, ctk.CTkButton] = {}

        self._build_ui()
        self._setup_logging()
        self._start_status_loop()

    # ── UI Build ──────────────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Top header ──────────────────────────────────────────────────────
        header = ctk.CTkFrame(self.root, fg_color=BG_PANEL, height=64, corner_radius=0)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        make_label(
            header, "  ⚡ IBKR → Discord Trade Forwarder",
            size=18, weight="bold", color=ACCENT
        ).pack(side="left", padx=16, pady=14)

        make_label(
            header, "Real-time trade notifications",
            size=12, color=TEXT_SEC
        ).pack(side="left", pady=14)

        self._global_status_lbl = make_label(
            header, "● All Idle", size=12, color=TEXT_SEC
        )
        self._global_status_lbl.pack(side="right", padx=20)

        # ── Left sidebar: badge strip ────────────────────────────────────────
        sidebar = ctk.CTkFrame(self.root, fg_color=BG_PANEL, width=210, corner_radius=0)
        sidebar.pack(fill="y", side="left", padx=0)
        sidebar.pack_propagate(False)

        make_label(sidebar, "ACCOUNTS", size=10, weight="bold",
                   color=TEXT_SEC).pack(anchor="w", padx=14, pady=(16, 4))

        for key in ("account_a", "account_b"):
            acfg = self.config["accounts"][key]
            badge = StatusBadge(sidebar, label=acfg["label"])
            badge.pack(fill="x", padx=8, pady=4)
            self._badges[key] = badge

        divider(sidebar).pack(fill="x", padx=8, pady=12)

        # Quick-start all
        make_btn(sidebar, "▶  Start All", command=self._start_all,
                 color=SUCCESS, width=180).pack(padx=14, pady=4)
        make_btn(sidebar, "■  Stop All", command=self._stop_all,
                 color=DANGER, width=180).pack(padx=14, pady=4)

        divider(sidebar).pack(fill="x", padx=8, pady=12)

        # Global settings link
        self._sw_autoreconnect = make_switch(sidebar, text="Auto Reconnect")
        if self.config["app"].get("auto_reconnect", True):
            self._sw_autoreconnect.select()
        self._sw_autoreconnect.pack(padx=14, pady=4)

        make_btn(sidebar, "💾  Save Config", command=self._save_config,
                 color=ACCENT, width=180).pack(padx=14, pady=4, side="bottom")

        make_label(sidebar, "v1.0 — IBKR Trade Bot",
                   size=9, color=TEXT_SEC).pack(side="bottom", pady=6)

        # ── Right: notebook tabs ──────────────────────────────────────────────
        right = ctk.CTkFrame(self.root, fg_color=BG_DARK)
        right.pack(fill="both", expand=True, side="left", padx=0)

        self.tabs = ctk.CTkTabview(
            right,
            fg_color=BG_PANEL,
            segmented_button_fg_color=BG_CARD,
            segmented_button_selected_color=ACCENT,
            segmented_button_selected_hover_color=BORDER,
            segmented_button_unselected_color=BG_CARD,
            segmented_button_unselected_hover_color=BORDER,
            text_color=TEXT_PRI,
            text_color_disabled=TEXT_SEC,
        )
        self.tabs.pack(fill="both", expand=True, padx=10, pady=10)

        for key in ("account_a", "account_b"):
            acfg = self.config["accounts"][key]
            tab_label = f"⚙  {acfg['label']}"
            self.tabs.add(tab_label)
            tab = self.tabs.tab(tab_label)
            self._build_account_tab(tab, key, acfg)

        self.tabs.add("📋  Activity Log")
        self._build_log_tab(self.tabs.tab("📋  Activity Log"))

        self.tabs.add("ℹ  Setup Guide")
        self._build_guide_tab(self.tabs.tab("ℹ  Setup Guide"))

    def _build_account_tab(self, tab, account_key: str, acfg: dict):
        """Build the config + control panel for one account."""
        # Top control strip
        ctrl = ctk.CTkFrame(tab, fg_color=BG_CARD, corner_radius=8)
        ctrl.pack(fill="x", padx=6, pady=(6, 4))

        enabled_var = tk.BooleanVar(value=acfg.get("enabled", False))
        sw = ctk.CTkSwitch(
            ctrl, text=f"Enable {acfg['label']}",
            variable=enabled_var,
            button_color=ACCENT, progress_color=ACCENT,
            text_color=TEXT_PRI,
        )
        sw.pack(side="left", padx=12, pady=8)

        start_btn = make_btn(
            ctrl, "▶ Start",
            command=lambda k=account_key: self._start_session(k),
            color=SUCCESS, width=100,
        )
        start_btn.pack(side="right", padx=6, pady=8)

        stop_btn = make_btn(
            ctrl, "■ Stop",
            command=lambda k=account_key: self._stop_session(k),
            color=DANGER, width=100,
        )
        stop_btn.configure(state="disabled")
        stop_btn.pack(side="right", padx=0, pady=8)

        test_btn = make_btn(
            ctrl, "🔔 Test Msg",
            command=lambda k=account_key: self._test_discord(k),
            color="#6e40c9", width=110,
        )
        test_btn.pack(side="right", padx=6, pady=8)

        self._start_btns[account_key] = start_btn
        self._stop_btns[account_key] = stop_btn

        # Config frame
        acf = AccountConfigFrame(tab, account_key=account_key, cfg=acfg)
        acf.pack(fill="both", expand=True, padx=6, pady=4)
        self._account_frames[account_key] = acf

        # Per-account mini log
        log_frame = ctk.CTkFrame(tab, fg_color=BG_CARD, corner_radius=8, height=110)
        log_frame.pack(fill="x", padx=6, pady=(4, 6))
        log_frame.pack_propagate(False)

        make_label(log_frame, "  Recent Activity", size=11,
                   color=TEXT_SEC, weight="bold").pack(anchor="w", padx=6, pady=2)
        log_box = ctk.CTkTextbox(
            log_frame, fg_color=BG_DARK, text_color=TEXT_PRI,
            font=ctk.CTkFont(family="Consolas", size=11),
            state="disabled",
        )
        log_box.pack(fill="both", expand=True, padx=4, pady=(0, 4))
        self._log_boxes[account_key] = log_box

    def _build_log_tab(self, tab):
        """Full activity log with unified output."""
        top = ctk.CTkFrame(tab, fg_color="transparent")
        top.pack(fill="x", padx=6, pady=6)
        make_label(top, "📋  Full Activity Log", size=14,
                   weight="bold", color=ACCENT).pack(side="left")
        make_btn(top, "🗑 Clear", command=self._clear_log,
                 color=BG_CARD, width=80).pack(side="right")

        self._main_log = ctk.CTkTextbox(
            tab,
            fg_color=BG_DARK,
            text_color=TEXT_PRI,
            font=ctk.CTkFont(family="Consolas", size=12),
            state="disabled",
        )
        self._main_log.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    def _build_guide_tab(self, tab):
        """Setup guide content."""
        scroll = ctk.CTkScrollableFrame(tab, fg_color=BG_PANEL)
        scroll.pack(fill="both", expand=True, padx=6, pady=6)

        guide_text = [
            ("🚀  Quick Setup Guide", 18, "bold", ACCENT),
            ("", 6, "normal", TEXT_PRI),
            ("STEP 1 — Install Requirements", 14, "bold", ACCENT2),
            ("Open a terminal and run:", 12, "normal", TEXT_SEC),
            ("  pip install ibapi customtkinter pillow requests", 12, "normal", TEXT_PRI),
            ("", 6, "normal", TEXT_PRI),
            ("STEP 2 — Configure IBKR TWS / IB Gateway", 14, "bold", ACCENT2),
            ("• Open TWS or IB Gateway and log into your account", 12, "normal", TEXT_PRI),
            ("• Go to: Edit → Global Configuration → API → Settings", 12, "normal", TEXT_PRI),
            ("• ✅  Check 'Enable ActiveX and Socket Clients'", 12, "normal", TEXT_PRI),
            ("• ✅  Uncheck 'Read-Only API' (required for real-time fills)", 12, "normal", TEXT_PRI),
            ("• Note the Socket Port (default: 7496 live, 7497 paper)", 12, "normal", TEXT_PRI),
            ("", 6, "normal", TEXT_PRI),
            ("STEP 3 — Create a Discord Webhook", 14, "bold", ACCENT2),
            ("• Open your Discord server  →  Channel Settings  →  Integrations", 12, "normal", TEXT_PRI),
            ("• Click 'Create Webhook', give it a name, copy the URL", 12, "normal", TEXT_PRI),
            ("• Paste the webhook URL into the 'Webhook URL' field in this app", 12, "normal", TEXT_PRI),
            ("", 6, "normal", TEXT_PRI),
            ("STEP 4 — Configure Ports per Account", 14, "bold", ACCENT2),
            ("• Account A (TWS paper)   → Port 7497, Client ID 1", 12, "normal", TEXT_PRI),
            ("• Account B (IB Gateway)  → Port 4001, Client ID 2", 12, "normal", TEXT_PRI),
            ("• Both accounts can run simultaneously", 12, "normal", TEXT_PRI),
            ("", 6, "normal", TEXT_PRI),
            ("STEP 5 — Test & Go Live", 14, "bold", ACCENT2),
            ("• Click '🔔 Test Msg' to verify your Discord webhook works", 12, "normal", TEXT_PRI),
            ("• Click '▶ Start' to begin monitoring, or 'Start All' for both accounts", 12, "normal", TEXT_PRI),
            ("• Place a paper trade in IBKR — it should appear in Discord within seconds", 12, "normal", TEXT_PRI),
            ("", 10, "normal", TEXT_PRI),
            ("⚠  Important Notes", 14, "bold", WARNING),
            ("• The app must stay running for trades to be forwarded", 12, "normal", TEXT_PRI),
            ("• IBKR only provides fills since midnight by default", 12, "normal", TEXT_PRI),
            ("• For TWS: set 'Show trades for → last 7 days' in Trade Log settings", 12, "normal", TEXT_PRI),
        ]

        for text, size, weight, color in guide_text:
            if not text:
                ctk.CTkFrame(scroll, fg_color="transparent", height=size).pack()
                continue
            make_label(scroll, text, size=size, weight=weight, color=color,
                       justify="left", anchor="w").pack(
                anchor="w", padx=16, pady=1, fill="x"
            )

    # ── Session control ────────────────────────────────────────────────────────

    def _get_account_cfg(self, key: str) -> dict:
        """Read current widget values into the config dict."""
        frame = self._account_frames.get(key)
        if frame:
            return frame.get_config()
        return self.config["accounts"][key]

    def _start_session(self, key: str):
        # Guard: already starting or running
        if key in self.sessions and self.sessions[key].is_running():
            return
        if key in getattr(self, "_starting", set()):
            return
        if not hasattr(self, "_starting"):
            self._starting = set()
        self._starting.add(key)

        # Disable start, show badge as "starting" immediately — keep UI responsive
        self._set_btn_state(key, running=True)
        self._badges[key].set_status("connecting")

        cfg = self._get_account_cfg(key)
        self.config["accounts"][key].update(cfg)
        save_config(self.config)

        def _do_start():
            import time
            try:
                # Small delay so the GUI renders the "CONNECTING" badge first
                time.sleep(0.5)
                sess = TradeSession(
                    account_key=key,
                    account_cfg=cfg,
                    app_cfg=self.config["app"],
                    on_log=self._on_log,
                )
                self.sessions[key] = sess
                # Extra delay before first connect attempt
                # (gives TWS/Gateway time to be ready on port)
                time.sleep(1.0)
                sess.start()
            except Exception as e:
                self._on_log(key, f"❌ Start error: {e}")
                self.root.after(0, lambda: self._set_btn_state(key, running=False))
                self.root.after(0, lambda: self._badges[key].set_status("disconnected"))
            finally:
                self._starting.discard(key)

        threading.Thread(target=_do_start, daemon=True, name=f"start-{key}").start()

    def _stop_session(self, key: str):
        # Disable stop button immediately — keep UI responsive
        self._set_btn_state(key, running=False)
        self._badges[key].set_status("idle")

        sess = self.sessions.pop(key, None)
        if sess is None:
            return

        def _do_stop():
            try:
                sess.stop()
            except Exception as e:
                self._on_log(key, f"Stop error (ignored): {e}")

        threading.Thread(target=_do_stop, daemon=True, name=f"stop-{key}").start()

    def _start_all(self):
        for key in ("account_a", "account_b"):
            self._start_session(key)

    def _stop_all(self):
        for key in list(self.sessions.keys()):
            self._stop_session(key)

    def _set_btn_state(self, key: str, running: bool):
        if key in self._start_btns:
            self._start_btns[key].configure(state="disabled" if running else "normal")
        if key in self._stop_btns:
            self._stop_btns[key].configure(state="normal" if running else "disabled")

    # ── Discord test ──────────────────────────────────────────────────────────

    def _test_discord(self, key: str):
        """Send a test embed to the configured Discord webhook."""
        import requests, datetime
        cfg = self._get_account_cfg(key)
        wh = cfg["discord"]["webhook_url"]
        if not wh:
            messagebox.showerror("Missing Webhook", "Please enter a Discord Webhook URL first.")
            return

        embed = {
            "title": "✅ Test Message — IBKR Trade Forwarder",
            "description": "If you can see this, your webhook is configured correctly!",
            "color": 3447003,
            "fields": [
                {"name": "Symbol",      "value": "**AAPL**",     "inline": True},
                {"name": "Side",        "value": "🟢 **BUY**",   "inline": True},
                {"name": "Qty",         "value": "**100**",       "inline": True},
                {"name": "Fill Price",  "value": "**USD 182.50**","inline": True},
                {"name": "Avg Price",   "value": "182.50",         "inline": True},
                {"name": "Order ID",    "value": "123456",         "inline": True},
            ],
            "footer": {"text": f"IBKR Trade Forwarder — Test • {datetime.datetime.now():%Y-%m-%d %H:%M:%S}"},
            "timestamp": datetime.datetime.utcnow().isoformat(),
        }
        payload = {
            "username": cfg["discord"].get("bot_name", "IBKR Trade Bot"),
            "embeds": [embed],
        }
        if cfg["discord"].get("avatar_url"):
            payload["avatar_url"] = cfg["discord"]["avatar_url"]

        def send():
            try:
                r = requests.post(wh, json=payload, timeout=8)
                if r.status_code in (200, 204):
                    self.root.after(0, lambda: messagebox.showinfo(
                        "Success!", "✅ Test message sent to Discord!"))
                else:
                    self.root.after(0, lambda: messagebox.showerror(
                        "Error", f"Discord returned: {r.status_code}\n{r.text[:200]}"))
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Error", str(e)))

        threading.Thread(target=send, daemon=True).start()

    # ── Logging ───────────────────────────────────────────────────────────────

    def _setup_logging(self):
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s",
                                datefmt="%H:%M:%S")
        handler = TextHandler(self._main_log)
        handler.setFormatter(fmt)
        logging.getLogger().addHandler(handler)
        logging.getLogger().setLevel(logging.INFO)

    def _on_log(self, account_key: str, message: str):
        """Receive log from a TradeSession and display it."""
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        acfg = self.config["accounts"].get(account_key, {})
        label = acfg.get("label", account_key)
        full_msg = f"[{ts}] [{label}] {message}\n"

        def _do():
            # Per-account log
            lb = self._log_boxes.get(account_key)
            if lb:
                lb.configure(state="normal")
                lb.insert("end", full_msg)
                lb.see("end")
                lb.configure(state="disabled")
            # Main log
            self._main_log.configure(state="normal")
            self._main_log.insert("end", full_msg)
            self._main_log.see("end")
            self._main_log.configure(state="disabled")

        self.root.after(0, _do)

    def _clear_log(self):
        self._main_log.configure(state="normal")
        self._main_log.delete("1.0", "end")
        self._main_log.configure(state="disabled")

    # ── Status polling loop ────────────────────────────────────────────────────

    def _start_status_loop(self):
        self._update_status()

    def _update_status(self):
        all_live = 0
        for key, sess in self.sessions.items():
            stats = sess.stats
            badge = self._badges.get(key)
            if badge:
                badge.set_status(stats["status"])
                badge.set_fills(stats["fills"], stats["sent"])
            if stats["status"] == "connected":
                all_live += 1

        if all_live == len(self.sessions) and self.sessions:
            self._global_status_lbl.configure(text=f"● {all_live} LIVE", text_color=ACCENT2)
        elif all_live > 0:
            self._global_status_lbl.configure(text=f"● {all_live} / {len(self.sessions)} LIVE",
                                              text_color=WARNING)
        else:
            self._global_status_lbl.configure(text="● All Idle", text_color=TEXT_SEC)

        self.root.after(1500, self._update_status)

    # ── Config save ─────────────────────────────────────────────────────────────

    def _save_config(self):
        for key in ("account_a", "account_b"):
            frame = self._account_frames.get(key)
            if frame:
                self.config["accounts"][key].update(frame.get_config())
        self.config["app"]["auto_reconnect"] = bool(self._sw_autoreconnect.get())

        # Hot-reload running sessions
        for key, sess in self.sessions.items():
            sess.update_config(
                self.config["accounts"][key],
                self.config["app"],
            )

        save_config(self.config)
        messagebox.showinfo("Saved", "✅ Configuration saved successfully!")

    # ── App lifecycle ──────────────────────────────────────────────────────────

    def _on_close(self):
        # Close all sessions in background then destroy window
        def _do_close():
            import time
            for key in list(self.sessions.keys()):
                try:
                    self.sessions[key].ibkr.stop()
                except Exception:
                    pass
            time.sleep(0.3)
            self.root.after(0, self.root.destroy)

        threading.Thread(target=_do_close, daemon=True).start()

    def run(self):
        self.root.mainloop()
