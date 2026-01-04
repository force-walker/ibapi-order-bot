from dataclasses import dataclass

@dataclass(frozen=True)
class SafetyPolicy:
    trading_mode: str
    live_ack: str
    max_order_qty: int
    allowed_symbols: tuple[str, ...]

    def assert_safe(self, symbol: str, qty: int):
        symbol = symbol.upper().strip()

        if self.trading_mode not in ("paper", "live"):
            raise ValueError("TRADING_MODE must be 'paper' or 'live'.")

        if self.trading_mode == "live" and self.live_ack != "YES":
            raise RuntimeError("Live trading is blocked (set I_UNDERSTAND_LIVE_TRADING=YES).")

        if qty <= 0:
            raise ValueError("Quantity must be positive.")

        if qty > self.max_order_qty:
            raise RuntimeError(f"Order qty {qty} exceeds MAX_ORDER_QTY={self.max_order_qty}.")

        if self.allowed_symbols and symbol not in self.allowed_symbols:
            raise RuntimeError(f"Symbol {symbol} is not in ALLOWED_SYMBOLS={','.join(self.allowed_symbols)}.")
