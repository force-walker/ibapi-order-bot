"""
IBAPI client implementation (to be implemented).

Intentionally kept minimal for educational/technical purposes.
Do not place secrets here. Use .env / environment variables.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from ibapi.client import EClient
from ibapi.wrapper import EWrapper
from ibapi.contract import Contract
from ibapi.order import Order

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

#import time
#from ibapi.order import Order

def _new_oca_group(prefix: str = "OCO") -> str:
    return f"{prefix}_{int(time.time()*1000)}"

def make_limit_sell(qty: int, limit_price: float, tif: str, oca_group: str) -> Order:
    o = Order()
    o.action = "SELL"
    o.orderType = "LMT"
    o.totalQuantity = qty
    o.lmtPrice = float(limit_price)
    o.tif = tif
    o.ocaGroup = oca_group
    o.ocaType = 1  # CANCEL_WITH_BLOCK (一般的な設定)
    return o

def make_stop_sell(qty: int, stop_price: float, tif: str, oca_group: str) -> Order:
    o = Order()
    o.action = "SELL"
    o.orderType = "STP"
    o.totalQuantity = qty
    o.auxPrice = float(stop_price)  # STOP価格
    o.tif = tif
    o.ocaGroup = oca_group
    o.ocaType = 1
    return o

@dataclass(frozen=True)
class DailyBar:
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(frozen=True)
class OpenOrderInfo:
    orderId: int
    symbol: str
    action: str
    orderType: str
    totalQuantity: float
    lmtPrice: float
    status: str


@dataclass(frozen=True)
class PositionInfo:
    account: str
    symbol: str
    position: float
    avgCost: float


class _IBApp(EWrapper, EClient):
    """
    Low-level IB API app: handles callbacks and request/response plumbing.
    Do NOT put trading decisions here.
    """
    def __init__(self) -> None:
        EClient.__init__(self, self)

        self._next_order_id: Optional[int] = None
        self._next_order_id_event = threading.Event()

        self._open_orders: List[OpenOrderInfo] = []
        self._open_orders_event = threading.Event()

        self._positions: List[PositionInfo] = []
        self._positions_event = threading.Event()

        self._errors: List[Tuple[int, int, str]] = []
        self._lock = threading.Lock()

        self._hist: Dict[int, List[DailyBar]] = {}
        self._hist_event: Dict[int, threading.Event] = {}

        self._reqid_symbol = {}   # reqId -> symbol


    def historicalData(self, reqId, bar) -> None:
        b = DailyBar(
            date=str(bar.date),
            open=float(bar.open),
            high=float(bar.high),
            low=float(bar.low),
            close=float(bar.close),
            volume=float(bar.volume),
        )
        with self._lock:
            self._hist.setdefault(reqId, []).append(b)

    def historicalDataEnd(self, reqId: int, start: str, end: str) -> None:
        ev = self._hist_event.get(reqId)
        if ev:
            ev.set()


    # ----- Core lifecycle -----

    def nextValidId(self, orderId: int) -> None:
        with self._lock:
            self._next_order_id = orderId
        self._next_order_id_event.set()

    def error(self, reqId: int, errorCode: int, errorString: str, advancedOrderRejectJson: str = "") -> None:
        with self._lock:
            self._errors.append((reqId, errorCode, errorString))

    # ----- Open Orders -----

    def openOrder(self, orderId: int, contract: Contract, order: Order, orderState) -> None:
        sym = getattr(contract, "symbol", "") or ""
        status = getattr(orderState, "status", "") or ""
        info = OpenOrderInfo(
            orderId=orderId,
            symbol=sym,
            action=order.action,
            orderType=order.orderType,
            totalQuantity=float(order.totalQuantity),
            lmtPrice=float(getattr(order, "lmtPrice", 0.0) or 0.0),
            status=status,
        )
        with self._lock:
            self._open_orders.append(info)

    def openOrderEnd(self) -> None:
        self._open_orders_event.set()

    # ----- Positions -----

    def position(self, account: str, contract: Contract, position: float, avgCost: float) -> None:
        sym = getattr(contract, "symbol", "") or ""
        info = PositionInfo(account=account, symbol=sym, position=float(position), avgCost=float(avgCost))
        with self._lock:
            self._positions.append(info)

    def positionEnd(self) -> None:
        self._positions_event.set()

    def error(self, reqId: int, errorCode: int, errorString: str, advancedOrderRejectJson: str = "") -> None:
        sym = ""
        with self._lock:
            self._errors.append((reqId, errorCode, errorString))
            sym = self._reqid_symbol.get(reqId, "")
        if sym:
            print(f"[IB ERROR] symbol={sym} reqId={reqId} code={errorCode} msg={errorString}")
        else:
            print(f"[IB ERROR] reqId={reqId} code={errorCode} msg={errorString}")


    def orderStatus(self, orderId, status, filled, remaining, avgFillPrice,
                    permId, parentId, lastFillPrice, clientId, whyHeld, mktCapPrice):
        print(f"[ORDER STATUS] orderId={orderId} status={status} filled={filled} remaining={remaining} avgFillPrice={avgFillPrice}")


class IBClient:
    """
    High-level client used by the rest of the project.

    Responsibilities:
    - connect / disconnect
    - fetch IB state (open orders, positions)
    - submit orders (Bracket: entry limit buy + take-profit limit sell)

    Non-responsibilities:
    - reading signals
    - deciding whether to trade
    - strategy logic
    """

    def __init__(self, host: str, port: int, client_id: int, timeout_sec: float = 10.0) -> None:
        self._host = host
        self._port = port
        self._client_id = client_id
        self._timeout = timeout_sec

        self._app = _IBApp()
        self._thread: Optional[threading.Thread] = None


    # ---------- Connection ----------

    def connect(self) -> None:
        if self._thread and self._thread.is_alive():
            return

        self._app.connect(self._host, self._port, self._client_id)

        # Start network loop in a background thread (required by ibapi)
        self._thread = threading.Thread(target=self._app.run, daemon=True)
        self._thread.start()

        # Wait for nextValidId to confirm connection is ready
        if not self._app._next_order_id_event.wait(timeout=self._timeout):
            raise TimeoutError("IB connection timeout: nextValidId not received.")

    def disconnect(self) -> None:
        try:
            self._app.disconnect()
        finally:
            # Give the network thread a moment to wind down
            time.sleep(0.2)

    # ---------- State fetch ----------

    def get_open_orders(self) -> List[OpenOrderInfo]:
        # Clear previous results
        with self._app._lock:
            self._app._open_orders.clear()
        self._app._open_orders_event.clear()

        self._app.reqOpenOrders()
        if not self._app._open_orders_event.wait(timeout=self._timeout):
            raise TimeoutError("Timeout while fetching open orders.")

        with self._app._lock:
            return list(self._app._open_orders)

    def get_positions(self) -> List[PositionInfo]:
        with self._app._lock:
            self._app._positions.clear()
        self._app._positions_event.clear()

        self._app.reqPositions()
        if not self._app._positions_event.wait(timeout=self._timeout):
            raise TimeoutError("Timeout while fetching positions.")

        with self._app._lock:
            return list(self._app._positions)

    # ---------- Order submission (Bracket: Take-profit only) ----------

    @staticmethod
    def _us_stock_contract(symbol: str, exchange: str = "SMART", currency: str = "USD") -> Contract:
        c = Contract()
        c.symbol = symbol.upper().strip()
        c.secType = "STK"
        c.exchange = exchange
        c.currency = currency
        c.primaryExchange = "NASDAQ"  # optional; adjust/remove if needed
        return c

    @staticmethod
    def _limit_order(action: str, qty: float, limit_price: float, account: Optional[str] = None) -> Order:
        o = Order()
        o.action = action
        o.orderType = "LMT"
        o.totalQuantity = qty
        o.lmtPrice = float(limit_price)
        if account:
            o.account = account
        o.eTradeOnly = False
        o.firmQuoteOnly = False
        return o

    def submit_takeprofit_exit_limit(
        self,
        symbol: str,
        qty: float,
        take_profit_price: float,
        exchange: str = "SMART",
        currency: str = "USD",
        account: Optional[str] = None,
        tif: str = "DAY",
    ) -> int:
        """
        For an EXISTING position, submit a take-profit LIMIT exit order only.

        NOTE:
        - This is NOT a bracket. It assumes you already hold the position.
        - The caller must decide qty (e.g., full position or partial).
        """
        contract = self._us_stock_contract(symbol, exchange=exchange, currency=currency)

        order_id = self._next_order_id()
        o = self._limit_order("SELL", qty, take_profit_price, account=account)
        o.tif = tif
        o.transmit = True

        self._app.placeOrder(order_id, contract, o)
        return order_id

    def submit_bracket_takeprofit(
        self,
        symbol: str,
        qty: float,
        entry_limit_price: float,
        take_profit_price: float,
        exchange: str = "SMART",
        currency: str = "USD",
        account: Optional[str] = None,
        tif: str = "DAY",
    ) -> Tuple[int, int]:
        """
        Submits a Bracket order with:
          Parent: BUY LMT @ entry_limit_price
          Child : SELL LMT @ take_profit_price (take-profit only)

        Returns: (parent_order_id, child_order_id)
        """
        contract = self._us_stock_contract(symbol, exchange=exchange, currency=currency)

        parent_id = self._next_order_id()
        child_id = parent_id + 1

        parent = self._limit_order("BUY", qty, entry_limit_price, account=account)
        parent.tif = tif
        parent.transmit = False  # important: do not transmit parent until child is attached

        child = self._limit_order("SELL", qty, take_profit_price, account=account)
        child.tif = tif
        child.parentId = parent_id
        child.transmit = True  # transmit both as a linked bracket

        # Send orders
        self._app.placeOrder(parent_id, contract, parent)
        self._app.placeOrder(child_id, contract, child)

        return parent_id, child_id

    def _next_order_id(self) -> int:
        with self._app._lock:
            if self._app._next_order_id is None:
                raise RuntimeError("nextValidId not available; are you connected?")
            oid = self._app._next_order_id
            # Reserve two IDs (parent+child)
            self._app._next_order_id += 2
            return oid

    def stock_contract(self, symbol: str, exchange: str = "SMART", currency: str = "USD"):
        return self._us_stock_contract(symbol, exchange=exchange, currency=currency)

    def place_exit_oco_tp_sl(self, *, contract, qty: int, tp_price: float, sl_price: float | None, tif: str = "DAY"):
        """
        Generic exit order placement:
        - TP: SELL LIMIT
        - SL: SELL STOP (optional)
        - If SL exists: place as OCO (same ocaGroup)
        """
        if qty <= 0:
            return None

        import time
        from ibapi.order import Order

        def _new_oca_group(prefix: str = "EXIT") -> str:
            return f"{prefix}_{int(time.time() * 1000)}"

        def _sell_limit(qty_: int, price_: float, tif_: str, oca_group: str | None) -> Order:
            o = Order()
            o.action = "SELL"
            o.orderType = "LMT"
            o.totalQuantity = int(qty_)
            o.lmtPrice = float(price_)
            o.tif = tif_
            if oca_group:
                o.ocaGroup = oca_group
                o.ocaType = 1
            return o

        def _sell_stop(qty_: int, stop_price_: float, tif_: str, oca_group: str | None) -> Order:
            o = Order()
            o.action = "SELL"
            o.orderType = "STP"
            o.totalQuantity = int(qty_)
            o.auxPrice = float(stop_price_)
            o.tif = tif_
            if oca_group:
                o.ocaGroup = oca_group
                o.ocaType = 1
            return o

        # TP only
        if sl_price is None:
            tp_id = self._next_order_id()
            tp = _sell_limit(qty, tp_price, tif, None)
            self._app.placeOrder(tp_id, contract, tp)
            return (tp_id,)

        # TP + SL as OCO
        oca = _new_oca_group("EXIT")
        tp_id = self._next_order_id()
        sl_id = self._next_order_id()

        tp = _sell_limit(qty, tp_price, tif, oca)
        sl = _sell_stop(qty, sl_price, tif, oca)

        self._app.placeOrder(tp_id, contract, tp)
        self._app.placeOrder(sl_id, contract, sl)
        return (tp_id, sl_id)


    def get_daily_bars(
        self,
        symbol: str,
        duration: str = "60 D",
        bar_size: str = "1 day",
        use_rth: int = 1,
    ) -> List[DailyBar]:
        """
        Fetch daily historical bars. Requires market data permissions (delayed may work).
        duration examples: "30 D", "60 D"
        """
        contract = self._us_stock_contract(symbol, exchange="SMART", currency="USD")

        req_id = int(time.time() * 1000) % 2_000_000_000  # simple unique-ish
        ev = threading.Event()

        with self._app._lock:
            self._app._hist[req_id] = []
            self._app._hist_event[req_id] = ev

        # endDateTime="" means "now"
        self._app.reqHistoricalData(
            reqId=req_id,
            contract=contract,
            endDateTime="",
            durationStr=duration,
            barSizeSetting=bar_size,
            whatToShow="TRADES",
            useRTH=use_rth,
            formatDate=1,
            keepUpToDate=False,
            chartOptions=[],
        )

        if not ev.wait(timeout=self._timeout):
            raise TimeoutError(f"Timeout while fetching historical data for {symbol}.")

        with self._app._lock:
            self._app._reqid_symbol[req_id] = symbol.upper().strip()


        with self._app._lock:
            bars = list(self._app._hist.get(req_id, []))
            # cleanup
            self._app._hist.pop(req_id, None)
            self._app._hist_event.pop(req_id, None)

        with self._app._lock:
            self._app._reqid_symbol.pop(req_id, None)

        return bars
