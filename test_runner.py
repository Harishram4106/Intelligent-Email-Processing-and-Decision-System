import sys
import os
import json
import time
import argparse
from typing import Any, Dict, List, Optional, Tuple

# Make sure we can import from app and email_filtering
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.ai_email_module import (
    build_prompt, 
    parse_json, 
    sanitize_input, 
    ai_call,
    validate_ai_output_strict,
    check_required_fields,
    validate_reply
)
from app.config import MODEL_NAME
from app.services.claude_client import client

# Section 7 Guard: Fail fast if Redis is accidentally imported
import sys
# Filter out common base modules that might contain 'redis' but aren't the library
# We want to check if the 'redis' package itself is in sys.modules
if "redis" in sys.modules:
    raise Exception("Redis usage detected in test_runner! Isolation failure.")


def run_ai_call(email_data: Dict[str, Any], retries: int = 2) -> Dict[str, Any]:
    """Runs the AI call via the app module and returns a rich result dict."""
    email_data = dict(email_data)
    prompt = build_prompt(email_data)
    
    start_time = time.time()
    try:
        parsed = ai_call(email_data)
        latency = time.time() - start_time
        
        return {
            "success": True,
            "prompt": prompt,
            "raw_output": json.dumps(parsed) if parsed else "",
            "parsed_output": parsed,
            "latency_sec": round(latency, 2),
            "input_tokens": 0,
            "output_tokens": 0,
            "attempt": 1
        }
    except Exception as e:
        return {
            "success": False,
            "prompt": prompt,
            "error": str(e),
            "attempt": 1
        }


def validate_test_result(parsed: Optional[Dict[str, Any]], expected: Optional[Dict[str, Any]]) -> Tuple[bool, List[str]]:
    """Validates the structure and optionally semantic correctness."""
    if not parsed:
        return False, ["invalid_json"]
        
    errors = []
    
    # 1. Structural + Type validation
    struct_ok, struct_errors = validate_ai_output_strict(parsed)
    if not struct_ok:
        errors.extend(struct_errors)
        
    # 2. Reply validation
    reply = parsed.get("reply_body")
    if not validate_reply(reply):
        errors.append("invalid_reply")
        
    # 3. Entity rules validation
    cat = parsed.get("category", "")
    ents = parsed.get("entities", {})
    if isinstance(cat, str) and isinstance(ents, dict):
        if not check_required_fields(cat, ents):
            errors.append("missing_required_entities")
            
    # 4. Expected semantics
    if expected:
        exp_cat = expected.get("category")
        if exp_cat and parsed.get("category") != exp_cat:
            errors.append(f"wrong_category (expected: '{exp_cat}', got: '{parsed.get('category')}')")
            
        exp_ents = expected.get("entities")
        if isinstance(exp_ents, dict):
            for k, v in exp_ents.items():
                if ents.get(k) != v:
                    errors.append(f"entity_mismatch for {k} (expected: '{v}', got: '{ents.get(k)}')")
                    
    return len(errors) == 0, errors


def run_single_test(test_case: Dict[str, Any], show_prompt: bool = False) -> Dict[str, Any]:
    input_data = test_case.get("input", test_case)
    expected = test_case.get("expected", None)
    name = test_case.get("name", "Single Test")
    
    # Ensure minimum fields
    if "thread_context" not in input_data:
        input_data["thread_context"] = []
    if "sender" not in input_data:
        input_data["sender"] = "test@example.com"
    if "subject" not in input_data:
        input_data["subject"] = "Test Email"
        
    print(f"\nRunning: {name} ...")
    
    res = run_ai_call(input_data)
    
    if not res.get("success"):
        print(f"  [ERROR] AI Call Failed: {res.get('error')}")
        return {"name": name, "status": "FAIL", "errors": ["ai_call_failed"]}
        
    parsed = res["parsed_output"]
    is_valid, errors = validate_test_result(parsed, expected)
    
    print("-" * 50)
    print(f"INPUT:")
    print(input_data.get("body", ""))
    print()
    if show_prompt:
        print(f"PROMPT SENT:\n{res['prompt']}\n")
        print(f"RAW LLM OUTPUT:\n{res['raw_output']}\n")
        
    print(f"OUTPUT:")
    print(json.dumps(parsed, indent=2) if parsed else "None")
    print()
    print("VALIDATION:")
    if is_valid:
        print("PASS")
    else:
        print(f"FAIL: {', '.join(errors)}")
    print("-" * 50)
    print(f"Latency: {res['latency_sec']}s | Tokens: {res['input_tokens']} in, {res['output_tokens']} out")
    
    return {
        "name": name,
        "input": input_data,
        "expected": expected,
        "status": "PASS" if is_valid else "FAIL",
        "errors": errors,
        "parsed": parsed,
        "raw": res["raw_output"],
        "metrics": {
            "latency_sec": res["latency_sec"],
            "input_tokens": res["input_tokens"],
            "output_tokens": res["output_tokens"]
        }
    }


def run_interactive_mode(debug: bool = False):
    print("\n" + "=" * 50)
    print("INTERACTIVE MODE (Type 'exit' at any prompt to quit)")
    print("=" * 50)
    
    while True:
        print("\nEnter email details:")
        subject = input("Subject: ").strip()
        if subject.lower() == "exit": break
        
        sender = input("Sender: ").strip()
        if sender.lower() == "exit": break
        
        print("Enter body (type END on a new line to finish):")
        body_lines = []
        while True:
            line = input()
            if line.strip() == "END":
                break
            if line.strip().lower() == "exit":
                return
            body_lines.append(line)
        body = "\n".join(body_lines)
        
        email_data = {
            "subject": subject,
            "sender": sender,
            "body": body,
            "thread_context": []
        }
        
        try:
            print("\nRunning AI Pipeline...")
            res = run_ai_call(email_data)
            
            if not res.get("success"):
                print(f"  [ERROR] AI Call Failed: {res.get('error')}")
                continue
                
            parsed = res["parsed_output"]
            is_valid, errors = validate_test_result(parsed, None)
            
            print("-" * 50)
            print("=== INPUT ===")
            print(f"Subject: {subject}")
            print(f"Body:\n{body}\n")
            
            if debug:
                print(f"=== PROMPT SENT ===\n{res.get('prompt')}\n")
                print(f"=== RAW LLM OUTPUT ===\n{res.get('raw_output')}\n")
            
            print("=== OUTPUT ===")
            if parsed:
                print(f"Category: {parsed.get('category')}")
                print(f"Confidence: {parsed.get('confidence')}")
                print(f"Entities: {json.dumps(parsed.get('entities'), indent=2)}")
                print(f"Reply:\n{parsed.get('reply_body')}")
            else:
                print("None (Failed to parse JSON)")
                
            print("\n=== VALIDATION ===")
            if is_valid:
                print("PASS")
            else:
                print("FAIL")
                print(f"Reason: {', '.join(errors)}")
            print("-" * 50)
            print(f"Latency: {res['latency_sec']}s | Tokens: {res['input_tokens']} in, {res['output_tokens']} out")
            
        except Exception as e:
            print("AI ERROR:", e)
            continue
            
        choice = input("\nRun another test? (y/n): ").strip().lower()
        if choice != 'y':
            break

def main():
    parser = argparse.ArgumentParser(description="Standalone AI Test Runner")
    parser.add_argument("--input", type=str, help="Path to a single test JSON file")
    parser.add_argument("--batch", type=str, help="Path to a batch tests JSON file")
    parser.add_argument("--debug", action="store_true", help="Show prompt and raw output")
    
    args = parser.parse_args()
    
    if not args.input and not args.batch:
        run_interactive_mode(args.debug)
        return
        
    results = []
    
    if args.input:
        with open(args.input, "r", encoding="utf-8") as f:
            test_case = json.load(f)
        results.append(run_single_test(test_case, show_prompt=args.debug))
        
    if args.batch:
        with open(args.batch, "r", encoding="utf-8") as f:
            batch_cases = json.load(f)
            
        print(f"Running batch of {len(batch_cases)} tests...")
        for tc in batch_cases:
            results.append(run_single_test(tc, show_prompt=args.debug))
            
        print("\n=== BATCH SUMMARY ===")
        print(f"{'Test Name':<30} | {'Category':<20} | {'Conf':<6} | {'Status'}")
        print("-" * 75)
        
        passed = 0
        for r in results:
            name = (r.get("name") or "")[:28]
            parsed = r.get("parsed") or {}
            cat = (parsed.get("category") or "None")[:18]
            conf = parsed.get("confidence")
            conf_str = f"{conf:.2f}" if isinstance(conf, float) else "N/A"
            status = r.get("status")
            if status == "PASS":
                passed += 1
            print(f"{name:<30} | {cat:<20} | {conf_str:<6} | {status}")
            
        print("-" * 75)
        print(f"Pass Rate: {passed}/{len(results)} ({(passed/len(results))*100:.1f}%)")
        
        fails = [r for r in results if r["status"] == "FAIL"]
        if fails:
            print("\nFailures Breakdown:")
            for f in fails:
                print(f" - {f['name']}: {', '.join(f['errors'])}")
                
    # Save logs
    os.makedirs("logs", exist_ok=True)
    log_file = os.path.join("logs", "test_results.json")
    with open(log_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"\nResults saved to {log_file}")


if __name__ == "__main__":
    main()
