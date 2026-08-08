"""
Task 2 — TAM Account Health Summariser
Generates a pre-QBR account brief from account data + ticket history.
Deterministic: temperature=0, fixed model.
"""

import json
import os
from datetime import datetime, timezone
from typing import Optional
from dotenv import load_dotenv
import groq

from src.data_loader import get_account, get_account_tickets
from prompts.registry import PROMPTS

load_dotenv()

PROMPT = PROMPTS["tam_brief"]


def generate_account_brief(account_id: str) -> dict:
    """
    Generate a TAM account brief for the given account_id.

    Args:
        account_id: e.g. "ACC-3847"

    Returns:
        Structured account brief dict
    """
    account = get_account(account_id)
    if account is None:
        return {
            "error": f"Account {account_id} not found in dataset.",
            "account_id": account_id
        }

    tickets = get_account_tickets(account_id, days=90)

    # Trim ticket bodies to avoid context overflow
    trimmed_tickets = []
    for t in tickets:
        tc = t.copy()
        tc["body"] = tc["body"][:500]
        trimmed_tickets.append(tc)

    client = groq.Groq(api_key=os.environ.get("GROQ_API_KEY", ""))

    user_msg = PROMPT["user_template"].format(
        account_json=json.dumps(account, indent=2),
        ticket_count=len(tickets),
        tickets_json=json.dumps(trimmed_tickets, indent=2)[:6000]
    )

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        temperature=0,  # deterministic
        messages=[
            {"role": "system", "content": PROMPT["system"]},
            {"role": "user", "content": user_msg}
        ],
        response_format={"type": "json_object"}
    )

    raw = response.choices[0].message.content.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    result = json.loads(raw.strip())

    result["generated_at"] = datetime.now(timezone.utc).isoformat()
    result["prompt_version"] = PROMPT["version"]
    result["tickets_analysed"] = len(tickets)
    return result
