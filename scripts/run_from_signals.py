from __future__ import annotations

import time
from typing import Dict, Set

from ibbot.config import Settings
from ibbot.safety import SafetyPolicy
from ibbot.ib_client import IBClient

from List_Signals_EODDATA import List as SIGNALS


def _symbols_with_open_orders(open_orders) -> Set[str]:
    return {o.symbol.upper() for o in open_orders if o.symbol}

def _take_profit_from_prev_close(prev_close: float, pct: float = 0.03) -> float:
    # 例：前日終値の3%上
    return round(prev_close * (1.0 + pct), 2)


def _positions_map(positions) -> Dict[str, float]:
    m: Dict[str, float] = {}
    for p in positions:
        if not p.symbol:
            continue
        sym = p.symbol.upper()
        if p.position != 0:
            m[sym] = float(p.position)
    return m


def _signals_map(signals) -> Dict[str, dict]:
    # symbol -> signal dict (last one wins if duplicates)
    m: Dict[str, dict] = {}
    for sig in signals:
        sym = str(sig.get("S", "")).upper().strip()
        if sym:
            m[sym] = sig
    return m


def _as_order_qty(pos_qty: float) -> float:
    # For US stocks this should be int, but keep float-safe.
    # If it's essentially an integer, cast to int.
    if abs(pos_qty - round(pos_qty)) < 1e-9:
        return float(int(round(pos_qty)))
    return float(abs(pos_qty))


def main() -> None:
    s = Settings()
    policy = SafetyPolicy(
        trading_mode=s.trading_mode,
        live_ack=s.live_ack,
        max_order_qty=s.max_order_qty,
        allowed_symbols=s.allowed_symbols,
    )

    sig_by_sym = _signals_map(SIGNALS)

    ib = IBClient(s.ib_host, s.ib_port, s.ib_client_id)
    ib.connect()

    try:
        open_orders = ib.get_open_orders()
        positions = ib.get_positions()

        open_syms = _symbols_with_open_orders(open_orders)
        pos_map = _positions_map(positions)

        print(f"Open orders symbols: {sorted(open_syms)}")
        print(f"Position symbols   : {sorted(pos_map.keys())}")
        print(f"Signals count      : {len(SIGNALS)}")

        # ---- 1) If position exists: submit FULL take-profit exit (if no open order for symbol) ----
        exit_submitted = 0
        exit_skipped_no_signal = 0
        exit_skipped_open_order = 0

        for sym, pos_qty in pos_map.items():
            if sym in open_syms:
                exit_skipped_open_order += 1
                continue

            sig = sig_by_sym.get(sym)
            if not sig:
                # no signal => no profit-take price => do nothing (safe)
                exit_skipped_no_signal += 1
                continue

            #tp = float(sig["Profit_Take"])
            prev_close = float(sig["C"])
            tp = _take_profit_from_prev_close(prev_close, 0.03)

            qty = _as_order_qty(abs(pos_qty))

            # This runner assumes LONG-only operation.
            # If you ever hold short, this should flip action (BUY to cover).
            # For now: submit SELL take-profit for long positions only.
            if pos_qty <= 0:
                print(f"SKIP EXIT {sym}: position is <= 0 (short/flat). pos={pos_qty}")
                continue

            # Safety guard
            policy.assert_safe(sym, int(qty) if qty >= 1 else 1)

            order_id = ib.submit_takeprofit_exit_limit(
                symbol=sym,
                qty=qty,
                take_profit_price=tp,
                exchange="SMART",
                currency="USD",
                account=None,
                tif="DAY",
            )
            exit_submitted += 1
            print(f"EXIT_SUBMITTED {sym}: qty={qty} tp={tp} id={order_id}")

        # ---- Refresh open orders after exits ----
        time.sleep(1.0)
        open_orders2 = ib.get_open_orders()
        open_syms2 = _symbols_with_open_orders(open_orders2)

        # ---- 2) If NO position and NO open order: submit new entry bracket for BUY signals ----
        entry_submitted = 0
        entry_skipped_open_order = 0
        entry_skipped_has_position = 0
        entry_skipped_not_buy = 0

        for sig in SIGNALS:
            sym = str(sig.get("S", "")).upper().strip()
            side = str(sig.get("Side", "")).upper().strip()

            if not sym or side != "BUY":
                entry_skipped_not_buy += 1
                continue

            # Rule: if any open order exists for the symbol -> do nothing
            if sym in open_syms2:
                entry_skipped_open_order += 1
                continue

            # Rule: if position exists -> ignore NEW entry signal
            if sym in pos_map:
                entry_skipped_has_position += 1
                continue

            qty = 1  # TODO: replace with your lot logic
            entry = float(sig["Limit"])
            tp = float(sig["Profit_Take"])

            policy.assert_safe(sym, qty)

            parent_id, child_id = ib.submit_bracket_takeprofit(
                symbol=sym,
                qty=qty,
                entry_limit_price=entry,
                take_profit_price=tp,
                exchange="SMART",
                currency="USD",
                account=None,
                tif="DAY",
            )
            entry_submitted += 1
            print(f"ENTRY_SUBMITTED {sym}: qty={qty} entry={entry} tp={tp} ids=({parent_id},{child_id})")

        print("\n=== SUMMARY ===")
        print(f"Exit submitted              : {exit_submitted}")
        print(f"Exit skipped (open order)   : {exit_skipped_open_order}")
        print(f"Exit skipped (no signal)    : {exit_skipped_no_signal}")
        print(f"Entry submitted             : {entry_submitted}")
        print(f"Entry skipped (open order)  : {entry_skipped_open_order}")
        print(f"Entry skipped (has position): {entry_skipped_has_position}")
        print(f"Entry skipped (not BUY)     : {entry_skipped_not_buy}")

    finally:
        ib.disconnect()


if __name__ == "__main__":
    main()
