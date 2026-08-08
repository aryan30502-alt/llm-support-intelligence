"""
Task 1 — Intelligent Ticket Triage Agent
Classifies incoming tickets, retrieves KB matches, drafts first responses.
"""

import json
import os
from typing import Union
from dotenv import load_dotenv
import groq

from src.retriever import get_retriever
from prompts.registry import PROMPTS

load_dotenv()

PROMPT = PROMPTS["triage"]


def triage_ticket(subject: str, body: str) -> dict:
    """
    Triage a support ticket.

    Args:
        subject: Ticket subject line
        body: Ticket body text

    Returns:
        Structured triage output dict
    """
    retriever = get_retriever()
    query = f"{subject} {body}"
    kb_results = retriever.retrieve(query, top_k=3)
    kb_context = retriever.format_context(kb_results)
    kb_filenames = [r["filename"] for r in kb_results]

    client = groq.Groq(api_key=os.environ.get("GROQ_API_KEY", ""))

    user_msg = PROMPT["user_template"].format(
        subject=subject,
        body=body[:3000],
        kb_context=kb_context
    )

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        temperature=0,
        messages=[
            {"role": "system", "content": PROMPT["system"]},
            {"role": "user", "content": user_msg}
        ],
        response_format={"type": "json_object"}
    )

    raw = response.choices[0].message.content.strip()
    # Strip markdown fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    result = json.loads(raw.strip())

    result["prompt_version"] = PROMPT["version"]
    result["kb_sources_considered"] = kb_filenames
    return result


def triage_from_json(ticket_json: dict) -> dict:
    """Accept a ticket dict with subject + body fields."""
    subject = ticket_json.get("subject", "")
    body = ticket_json.get("body", "")
    return triage_ticket(subject, body)
