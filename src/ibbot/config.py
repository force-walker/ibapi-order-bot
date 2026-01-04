from dataclasses import dataclass
import os
from dotenv import load_dotenv

load_dotenv()

def env(name, default=None):
    v = os.getenv(name, default)
    if v is None:
        raise RuntimeError(f"Missing env: {name}")
    return v

@dataclass(frozen=True)
class Settings:
    ib_host: str = env("IB_HOST", "127.0.0.1")
    ib_port: int = int(env("IB_PORT", "7497"))
    ib_client_id: int = int(env("IB_CLIENT_ID", "1"))

    trading_mode: str = env("TRADING_MODE", "paper").lower()
    live_ack: str = env("I_UNDERSTAND_LIVE_TRADING", "NO").upper()

    max_order_qty: int = int(env("MAX_ORDER_QTY", "1"))
    allowed_symbols: tuple[str, ...] = tuple(
        s.strip().upper() for s in env("ALLOWED_SYMBOLS", "").split(",") if s.strip()
    )
