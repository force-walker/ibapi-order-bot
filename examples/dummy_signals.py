"""
Dummy signal generator (EXAMPLE ONLY)

This file demonstrates the *format* of signals expected by the system.
All values are fictional.
"""

from datetime import date

def load_signals():
    return [
        {
            "symbol": "TESTA",
            "date": date(2025, 1, 3),
            "side": "BUY",
            "limit": 10.50,
            "profit_take": 11.20,
            "note": "example only"
        },
        {
            "symbol": "SAMPLEB",
            "date": date(2025, 1, 3),
            "side": "BUY",
            "limit": 25.00,
            "profit_take": 26.50,
            "note": "example only"
        }
    ]

if __name__ == "__main__":
    for s in load_signals():
        print(s)