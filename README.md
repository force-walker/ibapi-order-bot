# ibapi-order-bot

This is a Python-based **order execution framework** using
Interactive Brokers (**IB API / TWS / IB Gateway**).

It is intended **strictly for educational and research purposes**.
No investment advice, trading recommendations, or signal services are provided.

---

## Non-Advice / Educational Use

This project provides **impersonal, rules-based execution tooling only**.

- ❌ No trading signals
- ❌ No recommendations
- ❌ No portfolio advice

All decisions, configuration, and risks remain entirely with the user.

---

## What This Repository Does NOT Do (Important)

- It does **NOT** read or act on SNS polls, posts, or popularity metrics  
  (e.g. Twitter/X → automatic trading)
- It does **NOT** publish performance results or make future predictions
- It does **NOT** collect or store API keys or account information
- It does **NOT** execute trades on behalf of third parties  
  (runs only in each user’s local environment)

---

## Safety by Design (Default Settings)

- **Paper trading by default**: `TRADING_MODE=paper`
- **Live trading disabled** unless explicitly enabled
- **Quantity & symbol guards**  
  Orders failing safeguards such as `MAX_ORDER_QTY` or `ALLOWED_SYMBOLS`
  are **never sent**

- **Liquidity / participation guard concepts (reference only)**  
  The repository documents optional risk controls such as:
  - 21-day average dollar volume thresholds
  - Intraday participation-rate limits  
  These are **policy references only** and **not enforced by default**.

---

## Enabling Live Trading (Explicit Action Required)

Live trading is **impossible** in the default configuration.

To enable it (at your own responsibility), set **both**:

```env
TRADING_MODE=live
I_UNDERSTAND_LIVE_TRADING=YES
```

⚠️ If either value is missing, live orders are blocked.

---

## Non-Integration Policy (SNS / External Signals)

- No built-in ingestion of SNS posts, votes, or external signals
- No examples for “SNS popularity → automated execution”
- Any custom integration added by users is **entirely at their own risk**

---

## Position on Licensing & Regulations (Summary)

- This project is a **public execution tool**, not personalized advice
- If you plan monetization, delegated execution, or signal distribution,
  you must independently verify regulatory requirements in your jurisdiction
- **Not affiliated with Interactive Brokers (IBKR)**

---

## Requirements

- Windows 10 / 11 (PowerShell recommended)
- Python **3.10+**
- Interactive Brokers **TWS or IB Gateway**
- Paper Trading account strongly recommended

---

## Setup (Windows / PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -U pip
pip install -e ".[dev]"
Copy-Item .env.example .env
```

Configure IB connection settings in `.env`.

> **Never commit or share credentials.**

---

## Example Execution

### 1) Signal-based entry (Paper)

Reads a signal list and submits **new entry orders only if**:

- no open order exists for the symbol
- no position exists for the symbol
- signal side is BUY (long-only)

```powershell
python scripts/test_signals_paper.py
```

---

### 2) Exit orders for existing positions (Pattern B)

Submits **take-profit exit limit orders only** when:

- a long position exists
- no open order exists for the same symbol

Exit logic:

- SMA(20) calculated from IB daily historical data
- Exit limit price = SMA(20)
- Equivalent to “take profit when price touches SMA20”

```powershell
python scripts/exit_positions_sma_touch.py
```

---

## Directory Structure

```text
ibapi-order-bot/
├─ src/
│  └─ ibbot/
│     ├─ config.py        # Load .env and configuration
│     ├─ safety.py        # Safety guards (qty / symbols)
│     ├─ ib_client.py     # IB API client (EClient / EWrapper)
│     └─ strategies/      # Reference templates (no advice)
├─ scripts/
│  ├─ test_signals_paper.py
│  └─ exit_positions_sma_touch.py
├─ tests/
├─ .env.example
├─ pyproject.toml
├─ README.md
└─ LICENSE
```

---

## Security / Privacy

- `.env` is excluded via `.gitignore`
- API keys and account data are handled only via local environment variables
- Report issues or vulnerabilities via GitHub Issues / PRs

---

## Disclaimer

This software is provided **for informational and educational purposes only**
and does **not** constitute investment advice.

No warranties are provided.
The author and contributors are **not responsible** for any losses or damages,
including trading losses, execution failures, or data issues.

This project is **not affiliated with Interactive Brokers (IBKR)**.

---

## License

**Apache License 2.0** (recommended).

Include `LICENSE` and `NOTICE` when publishing.

---

## Contributing

Issues and PRs are welcome.

Features related to **signal distribution** or
**SNS-driven automated trading** will not be accepted,
in line with the non-advisory policy.
