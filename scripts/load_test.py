import sys
import time
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.pipeline import process_emails

def run_load_test():
    print("Simulating 100 emails...")
    start_time = time.time()
    
    summary = process_emails(max_emails=100, use_mock_data=True)
    
    latency = time.time() - start_time
    total = summary.get("fetched", 0)
    failed = summary.get("failed", 0)
    
    print(f"Latency: {latency:.2f}s")
    print(f"Success Rate: {((total - failed) / total * 100) if total else 0:.2f}%")
    print(f"Summary: {summary}")

if __name__ == "__main__":
    run_load_test()
