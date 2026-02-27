"""
IBKR TWS/IB Gateway API client.
Uses the native ibapi library.
Monitors execDetails in real-time and fires on_fill callbacks.
"""

import threading
import time
import logging
from typing import Callable, Optional, Dict, Any, List

from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
from ibapi.execution import Execution, ExecutionFilter
from ibapi.commission_report import CommissionReport

logger = logging.getLogger(__name__)


class IBKRWrapper(EWrapper):
    """Handles callbacks from TWS/IB Gateway."""

    def __init__(self, on_fill: Callable, on_status_change: Callable):
        super().__init__()
        self.on_fill = on_fill
        self.on_status_change = on_status_change
        self._executions: Dict[str, Dict] = {}
        self._commissions: Dict[str, CommissionReport] = {}
        self._lock = threading.Lock()
        self.connected = False
        self.account_id: str = ""

    # ── Connection ───────────────────────────────────────────────────────────

    def connectAck(self):
        logger.info("TWS connection acknowledged.")

    def nextValidId(self, orderId: int):
        self.connected = True
        self.on_status_change("connected")
        logger.info("Connected – next valid order ID: %d", orderId)

    def connectionClosed(self):
        self.connected = False
        self.on_status_change("disconnected")
        logger.warning("Connection to TWS/IB Gateway closed.")

    def error(self, reqId, errorCode, errorString, advancedOrderRejectJson=""):
        # Ignore informational messages (2100-series)
        if errorCode in (2104, 2106, 2108, 2158, 2103, 2105, 2107):
            logger.debug("TWS info [%d]: %s", errorCode, errorString)
            return
        if errorCode == 502:
            self.on_status_change("failed_auth")
        elif errorCode == 504:
            self.on_status_change("disconnected")
        logger.error("TWS error [reqId=%s code=%s]: %s", reqId, errorCode, errorString)
        self.on_status_change(f"error:{errorCode}:{errorString[:80]}")

    # ── Account ──────────────────────────────────────────────────────────────

    def managedAccounts(self, accountsList: str):
        accounts = [a.strip() for a in accountsList.split(",") if a.strip()]
        if accounts:
            self.account_id = accounts[0]
            logger.info("Managed accounts: %s", accounts)

    # ── Execution Fills ──────────────────────────────────────────────────────

    def execDetails(self, reqId: int, contract: Contract, execution: Execution):
        """Called for every fill (partial or full)."""
        with self._lock:
            exec_id = execution.execId
            if exec_id in self._executions:
                # Duplicate or correction — update
                logger.debug("Duplicate/correction execId=%s", exec_id)
            self._executions[exec_id] = {
                "contract": contract,
                "execution": execution,
                "commission": None,
            }
        logger.info(
            "Fill received: %s %s %s@%.4f (execId=%s)",
            execution.side,
            contract.symbol,
            execution.shares,
            execution.price,
            exec_id,
        )

    def commissionReport(self, commissionReport: CommissionReport):
        """Called right after execDetails for commission details."""
        with self._lock:
            exec_id = commissionReport.execId
            self._commissions[exec_id] = commissionReport
            if exec_id in self._executions:
                self._executions[exec_id]["commission"] = commissionReport
                data = self._executions.pop(exec_id)
                self._commissions.pop(exec_id, None)
        # Fire callback with complete fill data
        self.on_fill(
            contract=data["contract"],
            execution=data["execution"],
            commission=data["commission"],
        )

    def execDetailsEnd(self, reqId: int):
        logger.debug("execDetailsEnd reqId=%d", reqId)


class IBKRClient:
    """
    Wraps EClient + EWrapper for one IBKR connection.
    Automatically reconnects on disconnect.
    """

    def __init__(
        self,
        host: str,
        port: int,
        client_id: int,
        on_fill: Callable,
        on_status_change: Callable,
        auto_reconnect: bool = True,
        reconnect_delay: int = 5,
    ):
        self.host = host
        self.port = port
        self.client_id = client_id
        self.on_fill = on_fill
        self.on_status_change = on_status_change
        self.auto_reconnect = auto_reconnect
        self.reconnect_delay = reconnect_delay

        self._wrapper: Optional[IBKRWrapper] = None
        self._client: Optional[EClient] = None
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._seen_exec_ids: List[str] = []  # dedup on reconnect

    @property
    def is_connected(self) -> bool:
        return self._wrapper is not None and self._wrapper.connected

    @property
    def account_id(self) -> str:
        return self._wrapper.account_id if self._wrapper else ""

    def start(self):
        """Start connection loop in background thread."""
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self):
        """Disconnect and stop."""
        self._running = False
        if self._client and self._wrapper and self._wrapper.connected:
            try:
                self._client.disconnect()
            except Exception:
                pass

    def _run_loop(self):
        while self._running:
            try:
                self.on_status_change("connecting")
                self._wrapper = IBKRWrapper(
                    on_fill=self.on_fill,
                    on_status_change=self.on_status_change,
                )
                self._client = EClient(self._wrapper)
                self._client.connect(self.host, self.port, self.client_id)

                # Request live executions
                ef = ExecutionFilter()
                self._client.reqExecutions(10001, ef)

                self._client.run()  # Blocks until disconnected

            except Exception as e:
                logger.error("Connection error: %s", e)
                self.on_status_change("disconnected")

            if self._running and self.auto_reconnect:
                logger.info("Reconnecting in %ds…", self.reconnect_delay)
                self.on_status_change("reconnecting")
                time.sleep(self.reconnect_delay)
            else:
                break
