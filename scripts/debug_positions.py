# scripts/debug_positions.py
from ibbot.config import Settings
from ibbot.ib_client import IBClient

def main():
    s = Settings()

    # ✅ IBClient は (host, port, client_id) の順で作る
    ib = IBClient(
        s.ib_host,
        s.ib_port,
        s.ib_client_id,
    )

    ib.connect()

    positions = ib.get_positions()
    print("positions count:", len(positions))

    if positions:
        p = positions[0]
        print("type:", type(p))
        print("dir:", [a for a in dir(p) if not a.startswith("_")])

        for attr in ["symbol", "qty", "position", "avg_cost", "avgCost", "contract"]:
            print(attr, "=>", getattr(p, attr, None))

        if getattr(p, "contract", None) is not None:
            c = p.contract
            print("contract.symbol =>", getattr(c, "symbol", None))
            print("contract.secType =>", getattr(c, "secType", None))
            print("contract.exchange =>", getattr(c, "exchange", None))
            print("contract.currency =>", getattr(c, "currency", None))

    ib.disconnect()

if __name__ == "__main__":
    main()
