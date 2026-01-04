"""
Integration test runner (Paper):

- Loads signals from List_Signals_EODDATA.py
- Connects to IB (paper recommended)
- Fetches open orders and positions
- Rules (corrected):
    * if there is any open order for the symbol -> skip signal
    * if there is a position for the symbol     -> skip NEW ENTRY signal (new entries only)
    * if there is a position for the symbol     -> place/ensure an exit take-profit LIMIT order (separately)
- For BUY signals only:
    A) If NO position: submit bracket (entry BUY limit + take-profit SELL limit)
    B) If HAS position: submit take-profit exit limit only (no new entry)
"""
from __future__ import annotations

from typing import List, Set, Tuple

from ibbot.config import Settings
from ibbot.safety import SafetyPolicy
from ibbot.ib_client import IBClient

from List_Signals_EODDATA import List as SIGNALS

import time

def _symbols_with_open_orders(open_orders) -> Set[str]:
    return {o.symbol.upper() for o in open_orders if o.symbol}


def _positions_by_symbol(positions):
    # map: symbol -> position size (net)
    m = {}
    for p in positions:
        if not p.symbol:
            continue
        sym = p.symbol.upper()
        if p.position != 0:
            m[sym] = float(p.position)
    return m


def main() -> None:
    s = Settings()
    policy = SafetyPolicy(
        trading_mode=s.trading_mode,
        live_ack=s.live_ack,
        max_order_qty=s.max_order_qty,
        allowed_symbols=s.allowed_symbols,
    )

    ib = IBClient(s.ib_host, s.ib_port, s.ib_client_id)
    ib.connect()

    try:
        open_orders = ib.get_open_orders()
        positions = ib.get_positions()

        open_syms = _symbols_with_open_orders(open_orders)
        pos_map = _positions_by_symbol(positions)

        print(f"Open orders symbols: {sorted(open_syms)}")
        print(f"Position symbols   : {sorted(pos_map.keys())}")
        print(f"Signals count      : {len(SIGNALS)}")

        submitted_entries: List[Tuple[str, int, float, float]] = []
        submitted_exits: List[Tuple[str, int, float]] = []
        skipped: List[Tuple[str, str]] = []

        for sig in SIGNALS:
            sym = str(sig.get("S", "")).upper().strip()
            side = str(sig.get("Side", "")).upper().strip()

            if not sym or side != "BUY":
                skipped.append((sym or "?", "not BUY or empty symbol"))
                continue

            # Rule 1: if any open order exists for the symbol -> skip everything for this symbol
            if sym in open_syms:
                skipped.append((sym, "open order exists"))
                continue

            entry = float(sig["Limit"])
            tp = float(sig["Profit_Take"])

            if sym in pos_map:
                # HAS position -> do NOT enter. Place/ensure take-profit exit order instead.
                pos_qty = pos_map[sym]
                exit_qty = abs(int(pos_qty)) if abs(pos_qty) >= 1 else abs(pos_qty)

                # Safety guard: qty limit + allowlist
                policy.assert_safe(sym, int(exit_qty) if exit_qty >= 1 else 1)

                order_id = ib.submit_takeprofit_exit_limit(
                    symbol=sym,
                    qty=exit_qty,
                    take_profit_price=tp,
                    exchange="SMART",
                    currency="USD",
                    account=None,
                    tif="DAY",
                )
                submitted_exits.append((sym, int(exit_qty) if exit_qty >= 1 else 1, tp))
                print(f"EXIT_SUBMITTED {sym}: qty={exit_qty} tp={tp} id={order_id}")
                continue

            # NO position -> NEW entry via bracket
            qty = 1  # TODO: replace with your lot logic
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
            submitted_entries.append((sym, qty, entry, tp))
            print(f"ENTRY_SUBMITTED {sym}: qty={qty} entry={entry} tp={tp} ids=({parent_id},{child_id})")
            time.sleep(2.0)
            oo2 = ib.get_open_orders()
            print("AFTER SUBMIT open orders:", sorted({o.symbol for o in oo2 if o.symbol}))

        print("\n=== SUMMARY ===")
        print(f"Entry submitted: {len(submitted_entries)}")
        print(f"Exit submitted : {len(submitted_exits)}")
        print(f"Skipped        : {len(skipped)}")

        if skipped:
            print("\n--- Skipped details ---")
            for sym, reason in skipped:
                print(f"{sym}: {reason}")

    finally:
        ib.disconnect()


if __name__ == "__main__":
    main()
