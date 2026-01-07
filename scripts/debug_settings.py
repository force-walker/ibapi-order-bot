# scripts/debug_settings.py
from ibbot.config import Settings

s = Settings()

print("=== Settings attributes ===")
for k, v in vars(s).items():
    print(f"{k} = {v}")
