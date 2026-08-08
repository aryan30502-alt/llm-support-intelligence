"""
Data loader for tickets and accounts.
"""

import json
from pathlib import Path
from datetime import datetime, timedelta, timezone
from typing import List, Optional

DATA_DIR = Path(__file__).parent.parent / "data"


def load_tickets() -> List[dict]:
    with open(DATA_DIR / "tickets.json", encoding="utf-8") as f:
        return json.load(f)


def load_accounts() -> List[dict]:
    with open(DATA_DIR / "accounts.json", encoding="utf-8") as f:
        return json.load(f)


def get_account(account_id: str) -> Optional[dict]:
    accounts = load_accounts()
    account_map = {a["account_id"]: a for a in accounts}
    return account_map.get(account_id)


def get_account_tickets(account_id: str, days: int = 90) -> List[dict]:
    tickets = load_tickets()
    if not tickets:
        return []
    
    # Deterministic AS_OF_DATE derived from the dataset's maximum created_at date
    max_date_str = max(t["created_at"] for t in tickets)
    as_of_date = datetime.fromisoformat(max_date_str.replace("Z", "+00:00"))
    cutoff = as_of_date - timedelta(days=days)
    
    return [
        t for t in tickets
        if t["account_id"] == account_id
        and datetime.fromisoformat(t["created_at"].replace("Z", "+00:00")) > cutoff
    ]


def list_account_ids() -> List[str]:
    return [a["account_id"] for a in load_accounts()]
