"""
Paper Trading entry point.

This script is intentionally minimal.
- Does NOT place real orders
- Does NOT contain trading strategies
- For educational / technical demonstration only
"""

from ibbot.config import Settings
from ibbot.safety import SafetyPolicy

def main():
    settings = Settings()
    policy = SafetyPolicy(
        trading_mode=settings.trading_mode,
        live_ack=settings.live_ack,
        max_order_qty=settings.max_order_qty,
        allowed_symbols=settings.allowed_symbols,
    )

    print("=== Configuration Loaded ===")
    print(f"IB_HOST={settings.ib_host}")
    print(f"IB_PORT={settings.ib_port}")
    print(f"IB_CLIENT_ID={settings.ib_client_id}")
    print(f"TRADING_MODE={settings.trading_mode}")

    # Safety check example only (NO ORDER SENT)
    policy.assert_safe("AAPL", 1)
    print("Safety check passed (example only).")

if __name__ == "__main__":
    main()
