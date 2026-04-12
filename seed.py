import json
import os
import requests

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

API_URL = "https://inbound-carrier-sales-apinl2026-production-e6d5.up.railway.app"
API_KEY = os.getenv("ACME_API_KEY", "")

if not API_KEY:
    print("Set ACME_API_KEY in your .env file or as an environment variable")
    print("  export ACME_API_KEY=your-api-key")
    exit(1)

headers = {
    "x-api-key": API_KEY,
    "Content-Type": "application/json"
}

with open("call_mock_data.json") as f:
    mock_data = json.load(f)

print(f"Seeding {len(mock_data)} mock calls...")

response = requests.post(
    f"{API_URL}/calls/seed",
    headers=headers,
    json=mock_data
)

if response.status_code == 200:
    result = response.json()
    print(f"Success: {result['calls_added']} calls added, {result['total_calls']} total in database")
else:
    print(f"Error {response.status_code}: {response.text}")
