from __future__ import annotations

import time
from typing import Dict, Set

from ibbot.config import Settings
from ibbot.safety import SafetyPolicy
from ibbot.ib_client import IBClient


def _symbols_with_open_orders(open_orders) -> Set[str]:
    return {o.symbol.upper() for o in open_orders if o.symbol}


def _positions_map(positions) -> Dict[str, float]:
    m: Dict[str, float] = {}
    for p in positions:
        if not p.symbol:
            continue
        sym = p.symbol.upper()
        if p.position != 0:
            m[sym] = float(p.position)
    return m


def sma(values, n: int) -> float:
    if len(values) < n:
        raise ValueError(f"Not enough values for SMA{n}: {len(values)}")
    return sum(values[-n:]) / n


def round_price_usd(px: float) -> float:
    # US株のざっくり丸め（厳密ティックは次ステップ）
    return round(px, 2)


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
        pos_map = _positions_map(positions)

        print(f"Open orders symbols: {sorted(open_syms)}")
        print(f"Position symbols   : {sorted(pos_map.keys())}")

        submitted = 0
        skipped_open_order = 0
        skipped_not_long = 0
        skipped_hist_fail = 0

        for sym, pos_qty in pos_map.items():
            # 仕様B：同銘柄に未約定があれば手じまいを出さない
            if sym in open_syms:
                skipped_open_order += 1
                continue

            # 今回はロングのみ
            if pos_qty <= 0:
                skipped_not_long += 1
                continue

            # 日足を取り、SMA20を計算（直近20営業日クローズ平均）
            try:
                bars = ib.get_daily_bars(sym, duration="90 D", bar_size="1 day", use_rth=1)
                closes = [b.close for b in bars if b.close is not None]
                sma20 = sma(closes, 20)
                tp_price = round_price_usd(sma20)
            except Exception as e:
                print(f"SKIP {sym}: historical/SMA failed: {e}")
                skipped_hist_fail += 1
                continue

            qty = int(round(pos_qty))  # US株想定で整数

            policy.assert_safe(sym, qty)

            order_id = ib.submit_takeprofit_exit_limit(
                symbol=sym,
                qty=qty,
                take_profit_price=tp_price,
                exchange="SMART",
                currency="USD",
                account=None,
                tif="DAY",
            )
            submitted += 1
            print(f"EXIT_SUBMITTED {sym}: qty={qty} tp=SMA20({tp_price}) orderId={order_id}")

        time.sleep(1.0)
        oo2 = ib.get_open_orders()
        print("AFTER SUBMIT open orders:", sorted({o.symbol for o in oo2 if o.symbol}))

        print("\n=== SUMMARY ===")
        print(f"Exit submitted            : {submitted}")
        print(f"Skipped (open order)      : {skipped_open_order}")
        print(f"Skipped (not long)        : {skipped_not_long}")
        print(f"Skipped (hist/SMA failed) : {skipped_hist_fail}")

    finally:
        ib.disconnect()


if __name__ == "__main__":
    main()
