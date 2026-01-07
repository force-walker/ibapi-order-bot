from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class ExitPlan:
    symbol: str
    qty: int
    entry_price: float
    tp_price: float
    sl_price: Optional[float]
    tif: str
    reason: str


class FixedTpSlExit:
    """
    Exit #1: Fixed TP/SL (reward/risk fixed)
    - TP = entry_price * (1 + TP_PCT)
    - SL = entry_price * (1 + SL_PCT)  (optional)
    """
    name = "fixed_tp_sl"

    def build_plan(self, *, symbol: str, qty: float, entry_price: float, settings) -> Optional[ExitPlan]:
        if qty <= 0:
            return None
        if entry_price <= 0:
            return None

        # Settings attributes (snake_case)
        tp_pct = float(getattr(settings, "tp_pct", 0.010))
        sl_pct = float(getattr(settings, "sl_pct", -0.007))
        sl_enabled = str(getattr(settings, "sl_enabled", "1")).strip().lower() not in ("0", "false", "no", "off")
        tif = str(getattr(settings, "exit_tif", "DAY")).strip().upper()

        tp_price = round(entry_price * (1.0 + tp_pct), 2)
        sl_price = round(entry_price * (1.0 + sl_pct), 2) if sl_enabled else None

        return ExitPlan(
            symbol=symbol,
            qty=int(qty),
            entry_price=float(entry_price),
            tp_price=tp_price,
            sl_price=sl_price,
            tif=tif,
            reason=f"TP/SL fixed: tp={tp_pct:.2%} sl={sl_pct:.2%} sl_enabled={sl_enabled}",
        )
