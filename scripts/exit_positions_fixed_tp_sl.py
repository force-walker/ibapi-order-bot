from ibbot.config import Settings
from ibbot.ib_client import IBClient
from ibbot.strategies.exits.fixed_tp_sl import FixedTpSlExit, ExitPlan
import ibbot.strategies.exits.fixed_tp_sl as mod


def main():
    print("fixed_tp_sl loaded from:", mod.__file__)
    print("FixedTpSlExit has build_plan:", hasattr(FixedTpSlExit(), "build_plan"))

    s = Settings()

    ib = IBClient(s.ib_host, s.ib_port, s.ib_client_id)
    ib.connect()

    open_orders = ib.get_open_orders()
    open_syms = {o.symbol for o in open_orders}

    positions = ib.get_positions()
    print("Open orders symbols:", sorted(open_syms))
    print("Positions:", [(p.symbol, p.position, p.avgCost) for p in positions])

    strat = FixedTpSlExit()

    submitted = 0
    skipped_open = 0
    skipped_notlong = 0
    skipped_bad = 0

    for p in positions:
        symbol = p.symbol
        qty = float(p.position)
        entry_price = float(p.avgCost)

        if qty <= 0:
            skipped_notlong += 1
            continue

        # 同銘柄に既存注文があれば「何もしない」（安全）
        if symbol in open_syms:
            skipped_open += 1
            continue

        plan = strat.build_plan(symbol=symbol, qty=qty, entry_price=entry_price, settings=s)
        if plan is None:
            skipped_bad += 1
            continue

        contract = ib._us_stock_contract(plan.symbol)

        ids = ib.place_exit_oco_tp_sl(
            contract=contract,
            qty=plan.qty,
            tp_price=plan.tp_price,
            sl_price=plan.sl_price,
            tif=plan.tif,
        )
        print(f"EXIT_SUBMITTED {plan.symbol}: qty={plan.qty} entry={plan.entry_price:.4f} tp={plan.tp_price} sl={plan.sl_price} ids={ids} reason={plan.reason}")
        submitted += 1

    print("\n=== SUMMARY ===")
    print("Exit submitted       :", submitted)
    print("Skipped (open order) :", skipped_open)
    print("Skipped (not long)   :", skipped_notlong)
    print("Skipped (bad data)   :", skipped_bad)

    ib.disconnect()


if __name__ == "__main__":
    main()
