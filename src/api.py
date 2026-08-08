"""
FastAPI REST endpoints for Task 1 (triage) and Task 2 (TAM brief).

Run with:
    uvicorn src.api:app --reload
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional

from src.triage import triage_ticket
from src.tam_brief import generate_account_brief

from fastapi.responses import RedirectResponse

app = FastAPI(
    title="Zycus AI Support Tools",
    description="Intelligent ticket triage and TAM account health summariser.",
    version="1.0.0"
)

@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse(url="/docs")


# ---------- Task 1 ----------

class TicketInput(BaseModel):
    subject: str
    body: str


@app.post("/triage", summary="Triage a support ticket")
def triage_endpoint(ticket: TicketInput):
    """
    Accepts a raw support ticket (subject + body) and returns:
    - Product, product area, category, urgency (P1-P4)
    - Urgency reasoning
    - Recommended responder team
    - Matching KB doc (if any)
    - Draft first-response message
    """
    try:
        result = triage_ticket(ticket.subject, ticket.body)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ---------- Task 2 ----------

@app.get("/account/{account_id}/brief", summary="Generate TAM account brief")
def account_brief_endpoint(account_id: str):
    """
    Accepts an account_id and returns a pre-QBR account brief with:
    - Executive summary (3-5 sentences)
    - Open risks and flagged issues
    - Churn signals with direct ticket quotes
    - Recommended TAM talking points
    """
    try:
        result = generate_account_brief(account_id)
        if "error" in result:
            raise HTTPException(status_code=404, detail=result["error"])
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health")
def health():
    return {"status": "ok", "version": "1.0.0"}
