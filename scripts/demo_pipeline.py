
import sys
import os
import json
import uuid
from datetime import datetime, timezone

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.pipeline import _process_single_email
from app.db.database import SessionLocal
from app.models import Email

def run_demo():
    print("Starting Demo Pipeline (Direct Mode)...")
    
    # Load mock emails
    mock_file = "email_filtering/mock_emails.json"
    if not os.path.exists(mock_file):
        # Try root
        mock_file = "mock_emails.json"
        
    with open(mock_file, "r") as f:
        mock_emails = json.load(f)
    
    print(f"Loaded {len(mock_emails)} mock emails.")
    
    counters = {"auto_sent": 0, "manual_queue": 0, "failed": 0}
    
    for email in mock_emails:
        # Assign a unique email_id if not present
        if "email_id" not in email:
            email["email_id"] = f"demo-{uuid.uuid4()}"
            
        print(f"Processing: {email.get('subject', 'No Subject')} from {email.get('sender', 'Unknown')}")
        try:
            _process_single_email(email, counters)
        except Exception as e:
            print(f"Error processing email: {e}")
            
    print("\nDemo Pipeline Summary:")
    print(f"Auto Sent: {counters['auto_sent']}")
    print(f"Manual Queue: {counters['manual_queue']}")
    print(f"Failed: {counters['failed']}")
    print("\nCheck the dashboard at http://127.0.0.1:8000/dashboard")

if __name__ == "__main__":
    run_demo()
