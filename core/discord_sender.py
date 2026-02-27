"""
Discord webhook sender — sends formatted trade messages as embeds or plain text.
Supports fully custom message templates with deduplication.
"""

import time
import logging
import datetime
import threading
from typing import Optional, Dict, Any
import requests

logger = logging.getLogger(__name__)

# Color presets (decimal)
COLOR_GREEN = 3066993   # 0x2ECC71
COLOR_RED   = 15548997  # 0xED4245
COLOR_BLUE  = 3447003   # 0x3498DB
COLOR_GOLD  = 16766720  # 0xFFCC00
COLOR_GRAY  = 9936031   # 0x979C9F


def _side_emoji(side: str) -> str:
    s = side.upper()
    if s in ("BOT", "BUY"):
        return "🟢"
    if s in ("SLD", "SELL"):
        return "🔴"
    return "⚪"


def _side_label(side: str) -> str:
    s = side.upper()
    if s in ("BOT", "BUY"):
        return "BUY"
    if s in ("SLD", "SELL"):
        return "SELL"
    return side


def _is_exit(side: str) -> bool:
    # Rough heuristic: SLD usually closes long, BOT closes short.
    # The GUI lets user choose 'exit_on_sell' or 'exit_on_buy'.
    return False  # caller decides


class DiscordSender:
    """
    Sends trade notifications to a Discord channel via webhook.
    Includes rate-limit handling and deduplication.
    """

    RATE_LIMIT_DELAY = 1.1  # seconds between sends (Discord allows ~30/min)

    def __init__(self, webhook_url: str, config: Dict[str, Any]):
        self.webhook_url = webhook_url
        self.config = config
        self._last_sent: float = 0.0
        self._seen_exec_ids: Dict[str, float] = {}
        self._dedup_window: float = 10.0  # seconds
        self._lock = threading.Lock()

    def update_config(self, config: Dict[str, Any]):
        self.config = config

    def update_webhook(self, webhook_url: str):
        self.webhook_url = webhook_url

    def send_fill(
        self,
        exec_id: str,
        symbol: str,
        side: str,
        quantity: float,
        fill_price: float,
        avg_price: float,
        order_id: int,
        account: str,
        timestamp: str,
        pnl: Optional[float],
        realized_pnl: Optional[float],
        currency: str = "USD",
        sec_type: str = "STK",
        exchange: str = "",
        commission: Optional[float] = None,
    ) -> bool:
        """Build and send the Discord message. Returns True on success."""
        if not self.webhook_url or self.webhook_url == "":
            logger.warning("No Discord webhook URL configured — skipping.")
            return False

        with self._lock:
            # Deduplication
            now = time.time()
            if exec_id in self._seen_exec_ids:
                age = now - self._seen_exec_ids[exec_id]
                if age < self._dedup_window:
                    logger.debug("Dedup: skipping execId=%s (%.1fs ago)", exec_id, age)
                    return False
            self._seen_exec_ids[exec_id] = now
            # Prune old entries
            self._seen_exec_ids = {
                k: v for k, v in self._seen_exec_ids.items()
                if now - v < 3600
            }

        cfg = self.config
        is_exit = False  # We do NOT try to guess entry vs exit automatically
        # We always show the same template; the color differs

        side_label = _side_label(side)
        side_emoji = _side_emoji(side)
        color = COLOR_GREEN if side_label == "BUY" else COLOR_RED

        if cfg.get("embed_style", True):
            payload = self._build_embed(
                symbol=symbol,
                side_label=side_label,
                side_emoji=side_emoji,
                quantity=quantity,
                fill_price=fill_price,
                avg_price=avg_price,
                order_id=order_id,
                account=account,
                timestamp=timestamp,
                pnl=pnl,
                realized_pnl=realized_pnl,
                currency=currency,
                sec_type=sec_type,
                exchange=exchange,
                commission=commission,
                color=color,
                cfg=cfg,
            )
        else:
            payload = self._build_plain(
                symbol=symbol,
                side_label=side_label,
                side_emoji=side_emoji,
                quantity=quantity,
                fill_price=fill_price,
                avg_price=avg_price,
                order_id=order_id,
                account=account,
                timestamp=timestamp,
                pnl=pnl,
                realized_pnl=realized_pnl,
                cfg=cfg,
            )

        # Rate limit
        with self._lock:
            elapsed = time.time() - self._last_sent
            if elapsed < self.RATE_LIMIT_DELAY:
                time.sleep(self.RATE_LIMIT_DELAY - elapsed)
            self._last_sent = time.time()

        return self._post(payload)

    # ─────────────────────────────────────────────────────────────────────────
    # Private helpers
    # ─────────────────────────────────────────────────────────────────────────

    def _build_embed(
        self, symbol, side_label, side_emoji, quantity,
        fill_price, avg_price, order_id, account, timestamp,
        pnl, realized_pnl, currency, sec_type, exchange,
        commission, color, cfg
    ) -> dict:
        title = cfg.get("entry_title", "📈 Trade Executed")
        footer = cfg.get("footer_text", "IBKR Trade Forwarder")
        bot_name = self.config.get("_bot_name", "IBKR Trade Bot")

        # Core fields — always shown
        fields = [
            {"name": "Symbol", "value": f"**{symbol}**", "inline": True},
            {"name": "Side",   "value": f"{side_emoji} **{side_label}**", "inline": True},
            {"name": "Qty",    "value": f"**{quantity:,.0f}**", "inline": True},
            {"name": "Fill Price",
             "value": f"**{currency} {fill_price:,.4f}**", "inline": True},
        ]

        if cfg.get("show_avg_price", True):
            fields.append(
                {"name": "Avg Price",
                 "value": f"{currency} {avg_price:,.4f}", "inline": True}
            )

        if sec_type:
            fields.append({"name": "Type", "value": sec_type, "inline": True})

        if cfg.get("show_order_id", True):
            fields.append({"name": "Order ID", "value": str(order_id), "inline": True})

        if exchange:
            fields.append({"name": "Exchange", "value": exchange, "inline": True})

        if cfg.get("show_account", False) and account:
            fields.append({"name": "Account", "value": f"||{account}||", "inline": True})

        if commission is not None:
            fields.append(
                {"name": "Commission",
                 "value": f"{currency} {commission:,.4f}", "inline": True}
            )

        if cfg.get("show_pnl", True):
            if realized_pnl is not None and realized_pnl != 0:
                pnl_str = f"{'🟢 +' if realized_pnl >= 0 else '🔴 '}{currency} {realized_pnl:,.2f}"
                fields.append({"name": "Realized P&L", "value": pnl_str, "inline": True})

        embed = {
            "title": title,
            "color": color,
            "fields": fields,
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "footer": {"text": f"{footer} • {timestamp}"},
        }

        payload = {
            "username": bot_name,
            "embeds": [embed],
        }

        avatar = self.config.get("_avatar_url", "")
        if avatar:
            payload["avatar_url"] = avatar

        return payload

    def _build_plain(
        self, symbol, side_label, side_emoji, quantity,
        fill_price, avg_price, order_id, account, timestamp,
        pnl, realized_pnl, cfg
    ) -> dict:
        lines = [
            f"**{cfg.get('entry_title', '📈 Trade Executed')}**",
            f"",
            f"Symbol: **{symbol}** | Side: {side_emoji} **{side_label}**",
            f"Qty: **{quantity:,.0f}** | Fill: **{fill_price:,.4f}**",
        ]
        if cfg.get("show_avg_price", True):
            lines.append(f"Avg Price: {avg_price:,.4f}")
        if cfg.get("show_order_id", True):
            lines.append(f"Order ID: {order_id}")
        if cfg.get("show_account", False) and account:
            lines.append(f"Account: ||{account}||")
        if cfg.get("show_pnl", True) and realized_pnl is not None and realized_pnl != 0:
            pnl_str = f"{'🟢 +' if realized_pnl >= 0 else '🔴 '}{realized_pnl:,.2f}"
            lines.append(f"P&L: {pnl_str}")
        lines.append(f"\n*{timestamp}*")

        return {
            "username": self.config.get("_bot_name", "IBKR Trade Bot"),
            "content": "\n".join(lines),
        }

    def _post(self, payload: dict) -> bool:
        try:
            resp = requests.post(
                self.webhook_url,
                json=payload,
                timeout=10,
            )
            if resp.status_code in (200, 204):
                logger.info("Discord message sent successfully.")
                return True
            elif resp.status_code == 429:
                retry_after = float(resp.json().get("retry_after", 1))
                logger.warning("Discord rate limited — retrying after %.2fs", retry_after)
                time.sleep(retry_after + 0.1)
                resp2 = requests.post(self.webhook_url, json=payload, timeout=10)
                return resp2.status_code in (200, 204)
            else:
                logger.error(
                    "Discord webhook error: %s %s",
                    resp.status_code, resp.text[:200]
                )
                return False
        except requests.RequestException as e:
            logger.error("Discord request failed: %s", e)
            return False
