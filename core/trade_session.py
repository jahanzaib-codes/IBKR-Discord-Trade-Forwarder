"""
Trade session — wires together IBKRClient + DiscordSender for one account.
"""

import logging
import datetime
from typing import Callable, Dict, Any, Optional

from ibapi.contract import Contract
from ibapi.execution import Execution
from ibapi.commission_report import CommissionReport

from .ibkr_client import IBKRClient
from .discord_sender import DiscordSender

logger = logging.getLogger(__name__)


class TradeSession:
    """
    One session = one IBKR connection + one Discord webhook.
    Handles the on_fill event and routes to Discord.
    """

    def __init__(
        self,
        account_key: str,
        account_cfg: Dict[str, Any],
        app_cfg: Dict[str, Any],
        on_log: Callable[[str, str], None],  # (account_key, message)
    ):
        self.account_key = account_key
        self.account_cfg = account_cfg
        self.app_cfg = app_cfg
        self.on_log = on_log

        self.status = "idle"
        self._total_fills = 0
        self._total_sent = 0

        ibkr_cfg = account_cfg["ibkr"]
        discord_cfg = account_cfg["discord"]
        fmt_cfg = {**account_cfg["message_format"],
                   "_bot_name": discord_cfg["bot_name"],
                   "_avatar_url": discord_cfg.get("avatar_url", "")}

        self.discord = DiscordSender(
            webhook_url=discord_cfg["webhook_url"],
            config=fmt_cfg,
        )

        self.ibkr = IBKRClient(
            host=ibkr_cfg["host"],
            port=ibkr_cfg["port"],
            client_id=ibkr_cfg["client_id"],
            on_fill=self._on_fill,
            on_status_change=self._on_status,
            auto_reconnect=app_cfg.get("auto_reconnect", True),
            reconnect_delay=app_cfg.get("reconnect_delay", 5),
        )

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def start(self):
        """Start the IBKR connection."""
        self.ibkr.start()
        self._log(f"Session started (port {self.account_cfg['ibkr']['port']})")

    def stop(self):
        """Stop and disconnect."""
        self.ibkr.stop()
        self.status = "idle"
        self._log("Session stopped.")

    def is_running(self) -> bool:
        return self.ibkr.is_connected

    def update_config(self, account_cfg: Dict[str, Any], app_cfg: Dict[str, Any]):
        """Hot-reload config without reconnecting."""
        self.account_cfg = account_cfg
        self.app_cfg = app_cfg
        discord_cfg = account_cfg["discord"]
        fmt_cfg = {**account_cfg["message_format"],
                   "_bot_name": discord_cfg["bot_name"],
                   "_avatar_url": discord_cfg.get("avatar_url", "")}
        self.discord.update_webhook(discord_cfg["webhook_url"])
        self.discord.update_config(fmt_cfg)

    # ── Callbacks ─────────────────────────────────────────────────────────────

    def _on_status(self, status: str):
        self.status = status
        self._log(f"Status → {status}")

    def _on_fill(
        self,
        contract: Contract,
        execution: Execution,
        commission: Optional[CommissionReport],
    ):
        self._total_fills += 1
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        realized_pnl = None
        comm_value = None
        if commission:
            realized_pnl = commission.realizedPNL if commission.realizedPNL < 1e20 else None
            comm_value = commission.commission if commission.commission < 1e20 else None

        self._log(
            f"FILL #{self._total_fills} | {execution.side} "
            f"{execution.shares} {contract.symbol} @ {execution.price:.4f}"
        )

        ok = self.discord.send_fill(
            exec_id=execution.execId,
            symbol=contract.symbol,
            side=execution.side,
            quantity=execution.shares,
            fill_price=execution.price,
            avg_price=execution.avgPrice,
            order_id=execution.orderId,
            account=execution.acctNumber,
            timestamp=ts,
            pnl=None,
            realized_pnl=realized_pnl,
            currency=contract.currency or "USD",
            sec_type=contract.secType or "STK",
            exchange=contract.exchange or "",
            commission=comm_value,
        )
        if ok:
            self._total_sent += 1
            self._log(f"✅ Discord message sent ({self._total_sent} total)")
        else:
            self._log("❌ Failed to send Discord message — check webhook URL")

    def _log(self, msg: str):
        logger.info("[%s] %s", self.account_key, msg)
        self.on_log(self.account_key, msg)

    @property
    def stats(self):
        return {
            "fills": self._total_fills,
            "sent": self._total_sent,
            "status": self.status,
        }
