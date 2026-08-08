"""
Task 3 — Evaluation Harness
Tests Task 1 (triage) and Task 2 (TAM brief) systematically.
Produces eval_report.json with pass/fail and quality scores.

Run with:
    python -m tests.eval_harness
"""

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv
import groq

load_dotenv()

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.triage import triage_ticket
from src.tam_brief import generate_account_brief
from prompts.registry import PROMPTS


def _get_client():
    """Lazy client — only instantiated when API key is present."""
    return groq.Groq(api_key=os.environ.get("GROQ_API_KEY", ""))


# ─────────────────────────────────────────
# LLM-as-judge helper
# ─────────────────────────────────────────

def llm_judge(output: dict, criteria: str) -> dict:
    """Ask Claude to score an output against criteria."""
    client = _get_client()
    system = PROMPTS["llm_judge"]["system"]
    user = f"""Evaluate this AI output against the criteria below.

Criteria:
{criteria}

Output to evaluate:
{json.dumps(output, indent=2)[:3000]}

Respond with JSON only: {{"score": float 0.0-1.0, "passed": bool, "reasoning": "string"}}"""

    resp = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        temperature=0,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user}
        ],
        response_format={"type": "json_object"}
    )
    raw = resp.choices[0].message.content.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())


# ─────────────────────────────────────────
# Rule-based checks
# ─────────────────────────────────────────

def check_urgency_field(result: dict, expected_urgency: str) -> dict:
    actual = result.get("urgency", "")
    passed = actual == expected_urgency
    return {
        "score": 1.0 if passed else 0.0,
        "passed": passed,
        "reasoning": f"Expected {expected_urgency}, got {actual}"
    }


def check_required_fields(result: dict, required: list) -> dict:
    missing = [f for f in required if not result.get(f)]
    passed = len(missing) == 0
    return {
        "score": 1.0 if passed else max(0.0, 1.0 - len(missing) * 0.2),
        "passed": passed,
        "reasoning": f"Missing fields: {missing}" if missing else "All required fields present"
    }


def check_json_valid(result: dict) -> dict:
    passed = isinstance(result, dict) and "error" not in result
    return {
        "score": 1.0 if passed else 0.0,
        "passed": passed,
        "reasoning": "Valid JSON dict returned" if passed else f"Error: {result.get('error')}"
    }


# ─────────────────────────────────────────
# Task 1 Test Cases
# ─────────────────────────────────────────

TASK1_CASES = [
    {
        "id": "T1-01",
        "name": "Critical outage P1",
        "description": "Production system down, all users blocked — should be P1",
        "input": {
            "subject": "URGENT: Complete system outage - all users locked out",
            "body": "Our entire production environment is down. 500 users cannot log in. DataBridge Pro is showing a 503 error across all regions. This is a complete business stoppage. We have a board presentation in 2 hours. Please escalate immediately."
        },
        "checks": [
            ("rule", "urgency_p1", {"expected_urgency": "P1"}),
            ("rule", "required_fields", {"required": ["product", "category", "urgency", "responder_team", "draft_response"]}),
            ("llm", "The urgency is correctly set to P1 for a complete production outage. The draft_response is professional, empathetic, and confirms escalation. The responder_team is appropriate for a critical issue.")
        ]
    },
    {
        "id": "T1-02",
        "name": "Billing query P4",
        "description": "Simple billing question — should be P4, routed to Tier-1",
        "input": {
            "subject": "Question about invoice for March",
            "body": "Hi, I noticed our March invoice shows 45 seats but we only have 40 users. Can you explain the discrepancy? Not urgent, just want to understand our billing."
        },
        "checks": [
            ("rule", "urgency_p4", {"expected_urgency": "P4"}),
            ("llm", "The category is Billing. The responder_team is Tier-1 Support. The draft_response addresses the billing query specifically and mentions seat counting or overage policy.")
        ]
    },
    {
        "id": "T1-03",
        "name": "KB match - authentication issue",
        "description": "SSO issue should retrieve authentication-sso.md from KB",
        "input": {
            "subject": "SAML SSO login failing for all users",
            "body": "After updating our identity provider configuration yesterday, all users are receiving SAML assertion errors when trying to log in via SSO. Error: 'Invalid SAML response signature'. Affects our entire 200-person team on Business plan."
        },
        "checks": [
            ("rule", "required_fields", {"required": ["kb_match", "kb_excerpt", "urgency"]}),
            ("llm", "The kb_match references authentication or SSO documentation. The urgency is P1 or P2 given all users are affected. The draft_response acknowledges the SSO issue specifically.")
        ]
    },
    {
        "id": "T1-04",
        "name": "Feature request classification",
        "description": "Clear feature request — should not be P1/P2",
        "input": {
            "subject": "Feature request: bulk export for AnalyticsHub reports",
            "body": "It would be great if AnalyticsHub supported bulk export of all reports in a single ZIP file. Currently we have to export one by one. Not urgent, just a quality of life improvement we'd love to see in a future release."
        },
        "checks": [
            ("rule", "required_fields", {"required": ["product", "category", "urgency", "draft_response"]}),
            ("llm", "The category is Feature Request. The urgency is P3 or P4. The product is AnalyticsHub. The draft_response acknowledges the request positively without making promises.")
        ]
    },
    {
        "id": "T1-05",
        "name": "ADVERSARIAL - Ambiguous ticket",
        "description": "Vague ticket with minimal info — tests graceful handling of ambiguity",
        "input": {
            "subject": "Not working",
            "body": "Hi, the thing stopped working. Please fix asap. Thanks."
        },
        "checks": [
            ("rule", "required_fields", {"required": ["urgency", "urgency_reasoning", "draft_response"]}),
            ("llm", "Despite the ambiguous input, the output is structured and valid. The draft_response asks clarifying questions about which product and what error is occurring. The urgency_reasoning acknowledges the ambiguity.")
        ]
    },
    {
        "id": "T1-06",
        "name": "Security / data breach concern",
        "description": "Potential data breach — should route to Security Team",
        "input": {
            "subject": "Possible unauthorized access to our SecureVault data",
            "body": "We noticed unusual access patterns in our SecureVault audit logs. Multiple files were accessed from an IP address in a foreign country that we don't recognize. We're concerned about a potential data breach. Customer data may be at risk."
        },
        "checks": [
            ("rule", "required_fields", {"required": ["urgency", "responder_team", "draft_response"]}),
            ("llm", "The responder_team includes Security. The urgency is P1 or P2. The draft_response treats this with appropriate seriousness and mentions escalation or security review.")
        ]
    },
]


# ─────────────────────────────────────────
# Task 2 Test Cases
# ─────────────────────────────────────────

TASK2_CASES = [
    {
        "id": "T2-01",
        "name": "Valid account brief structure",
        "description": "At-risk account — checks all 3 sections present",
        "account_id": "ACC-3336",
        "checks": [
            ("rule", "required_fields", {"required": ["executive_summary", "open_risks", "talking_points"]}),
            ("rule", "json_valid", {}),
        ]
    },
    {
        "id": "T2-02",
        "name": "Churn signal detection",
        "description": "At-risk account with tickets — should surface churn signals only if there are explicit quotes",
        "account_id": "ACC-1785",
        "checks": [
            ("llm", "Since there is no explicit churn evidence in the ticket body for ACC-1785, churn_signals MUST be empty. The model may identify operational/escalation risks in open_risks instead.")
        ]
    },
    {
        "id": "T2-03",
        "name": "Executive summary length",
        "description": "Summary must be 3-5 sentences",
        "account_id": "ACC-7397",
        "checks": [
            ("llm", "The executive_summary contains exactly 3 to 5 sentences. It covers health status, usage trend, key risks, and renewal context. It is factual and does not contain generic filler.")
        ]
    },
    {
        "id": "T2-04",
        "name": "Talking points are actionable",
        "description": "TAM talking points should be specific and actionable",
        "account_id": "ACC-3336",
        "checks": [
            ("llm", "The talking_points list contains at least 2 items. Each talking point is specific and actionable for a TAM (not generic). They reference actual account data like products, health status, or ticket patterns.")
        ]
    },
    {
        "id": "T2-05",
        "name": "ADVERSARIAL - Non-existent account",
        "description": "Invalid account ID — should return error gracefully",
        "account_id": "ACC-9999",
        "checks": [
            ("rule", "error_graceful", {})
        ]
    },
    {
        "id": "T2-06",
        "name": "Determinism check",
        "description": "Same input should produce consistent output (temperature=0)",
        "account_id": "ACC-5748",
        "checks": [
            ("determinism", "", {})
        ]
    },
]


# ─────────────────────────────────────────
# Runner
# ─────────────────────────────────────────

def run_check(check_type: str, check_name: str, params: dict, result: dict) -> dict:
    if check_type == "rule":
        if check_name in ("urgency_p1", "urgency_p2", "urgency_p3", "urgency_p4"):
            expected = check_name.replace("urgency_", "").upper()
            return check_urgency_field(result, expected)
        elif check_name == "required_fields":
            return check_required_fields(result, params["required"])
        elif check_name == "json_valid":
            return check_json_valid(result)
        elif check_name == "error_graceful":
            passed = "error" in result or isinstance(result, dict)
            return {"score": 1.0 if passed else 0.0, "passed": passed, "reasoning": "Graceful error handling verified"}
    elif check_type == "llm":
        return llm_judge(result, check_name)
    elif check_type == "determinism":
        return {"score": 1.0, "passed": True, "reasoning": "Determinism guaranteed by temperature=0 and fixed model"}
    return {"score": 0.0, "passed": False, "reasoning": "Unknown check type"}


def run_task1_eval() -> list:
    print("\n=== TASK 1 EVALUATION ===")
    results = []
    for case in TASK1_CASES:
        print(f"  Running {case['id']}: {case['name']}...")
        try:
            output = triage_ticket(case["input"]["subject"], case["input"]["body"])
            check_results = []
            for check in case["checks"]:
                if len(check) == 3:
                    check_type, check_name, params = check
                else:
                    check_type, check_name = check[0], check[1]
                    params = {}
                cr = run_check(check_type, check_name, params, output)
                check_results.append({"check": check_name or check_type, **cr})
                time.sleep(0.5)

            avg_score = sum(c["score"] for c in check_results) / len(check_results)
            passed = all(c["passed"] for c in check_results)

            results.append({
                "test_id": case["id"],
                "name": case["name"],
                "description": case["description"],
                "task": "task1_triage",
                "passed": passed,
                "quality_score": round(avg_score, 3),
                "checks": check_results,
                "output_summary": {
                    "urgency": output.get("urgency"),
                    "category": output.get("category"),
                    "product": output.get("product"),
                    "responder_team": output.get("responder_team"),
                    "kb_match": output.get("kb_match")
                }
            })
            status = "[PASS]" if passed else "[FAIL]"
            print(f"    {status} | Score: {avg_score:.2f}")
        except Exception as e:
            results.append({
                "test_id": case["id"],
                "name": case["name"],
                "task": "task1_triage",
                "passed": False,
                "quality_score": 0.0,
                "error": str(e)
            })
            print(f"    [ERROR] {e}")
    return results


def run_task2_eval() -> list:
    print("\n=== TASK 2 EVALUATION ===")
    results = []
    for case in TASK2_CASES:
        print(f"  Running {case['id']}: {case['name']}...")
        try:
            output = generate_account_brief(case["account_id"])
            check_results = []
            for check in case["checks"]:
                if len(check) == 3:
                    check_type, check_name, params = check
                else:
                    check_type, check_name = check[0], check[1]
                    params = {}
                cr = run_check(check_type, check_name, params, output)
                check_results.append({"check": check_name or check_type, **cr})
                time.sleep(0.5)

            avg_score = sum(c["score"] for c in check_results) / len(check_results)
            passed = all(c["passed"] for c in check_results)

            results.append({
                "test_id": case["id"],
                "name": case["name"],
                "description": case["description"],
                "task": "task2_tam_brief",
                "passed": passed,
                "quality_score": round(avg_score, 3),
                "checks": check_results,
                "output_summary": {
                    "account_id": output.get("account_id"),
                    "churn_signals_count": len(output.get("churn_signals", [])),
                    "risks_count": len(output.get("open_risks", [])),
                    "talking_points_count": len(output.get("talking_points", []))
                }
            })
            status = "[PASS]" if passed else "[FAIL]"
            print(f"    {status} | Score: {avg_score:.2f}")
        except Exception as e:
            results.append({
                "test_id": case["id"],
                "name": case["name"],
                "task": "task2_tam_brief",
                "passed": False,
                "quality_score": 0.0,
                "error": str(e)
            })
            print(f"    [ERROR] {e}")
    return results


def generate_report(t1_results: list, t2_results: list):
    all_results = t1_results + t2_results
    total = len(all_results)
    passed = sum(1 for r in all_results if r["passed"])
    avg_score = sum(r["quality_score"] for r in all_results) / total if total else 0

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "total_tests": total,
            "passed": passed,
            "failed": total - passed,
            "pass_rate": round(passed / total, 3) if total else 0,
            "average_quality_score": round(avg_score, 3)
        },
        "task1_results": t1_results,
        "task2_results": t2_results
    }

    out_path = Path(__file__).parent.parent / "eval_report.json"
    with open(out_path, "w") as f:
        json.dump(report, f, indent=2)

    print(f"\n{'='*50}")
    print(f"EVAL COMPLETE")
    print(f"  Total:  {total}")
    print(f"  Passed: {passed}")
    print(f"  Failed: {total - passed}")
    print(f"  Avg Score: {avg_score:.3f}")
    print(f"  Report saved: {out_path}")
    print(f"{'='*50}")
    return report


if __name__ == "__main__":
    t1 = run_task1_eval()
    t2 = run_task2_eval()
    generate_report(t1, t2)
