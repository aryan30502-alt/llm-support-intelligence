import os
from dotenv import load_dotenv
load_dotenv()
from src.tam_brief import generate_account_brief
import json

def run_determinism_test():
    account_id = "ACC-3336"
    print(f"Running determinism test for {account_id} 3 times...")
    
    results = []
    for i in range(3):
        print(f"Run {i+1}...")
        res = generate_account_brief(account_id)
        # Strip generated_at as it will differ
        res.pop("generated_at", None)
        results.append(json.dumps(res, sort_keys=True))
    
    if results[0] == results[1] == results[2]:
        print("\n✅ DETERMINISM TEST PASSED: All 3 runs produced identical output structures, risk flags, quotes, and summaries.")
    else:
        print("\n❌ DETERMINISM TEST FAILED: Output drifted between runs.")
        for i, r in enumerate(results):
            print(f"--- Run {i+1} ---")
            print(r[:200] + "...")

if __name__ == "__main__":
    run_determinism_test()
