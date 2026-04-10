from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
import json
import os
from datetime import datetime, timedelta
from typing import Optional
from pydantic import BaseModel

app = FastAPI(title="Acme Logistics API")

# CORS so your dashboard can talk to the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- API Key Auth ---
API_KEY = os.getenv("API_KEY", "acmelogistics-demo-key")

def verify_api_key(x_api_key: str = Header(...)):
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="Invalid API key")

# --- Load data ---
with open("loads.json") as f:
    LOADS = json.load(f)

# --- Call log storage (in memory for demo) ---
call_logs = []


# ─────────────────────────────────────────
# Load Search
# ─────────────────────────────────────────
@app.get("/loads")
def search_loads(
    origin: Optional[str] = None,
    destination: Optional[str] = None,
    equipment_type: Optional[str] = None,
    pickup_datetime: Optional[str] = None,
    x_api_key: str = Header(...)
):
    verify_api_key(x_api_key)

    results = LOADS

    # Filter by origin — match on city name
    if origin:
        origin_city = origin.lower().split(",")[0].strip()
        results = [
            l for l in results
            if origin_city in l["origin"].lower()
        ]

    # Filter by equipment type
    if equipment_type:
        results = [
            l for l in results
            if equipment_type.lower() in l["equipment_type"].lower()
        ]

    # Filter by destination — soft match, fallback to origin+equipment if no results
    if destination and destination.lower() not in ["unknown", "open", ""]:
        destination_city = destination.lower().split(",")[0].strip()
        dest_results = [
            l for l in results
            if destination_city in l["destination"].lower()
        ]
        if dest_results:
            results = dest_results

    # Filter by pickup datetime — load must be within 48 hours of carrier availability
    if pickup_datetime and pickup_datetime not in ["unknown", ""]:
        try:
            requested_dt = None
            for fmt in ["%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S"]:
                try:
                    requested_dt = datetime.strptime(pickup_datetime, fmt)
                    break
                except ValueError:
                    continue
            if requested_dt:
                cutoff_dt = requested_dt + timedelta(hours=48)
                results = [
                    l for l in results
                    if requested_dt <= datetime.strptime(
                        l["pickup_datetime"], "%Y-%m-%dT%H:%M:%S"
                    ) <= cutoff_dt
                ]
        except Exception:
            pass

    if not results:
        return {
            "load_found": "no",
            "loads": []
        }

    load = results[0]
    return {
        "load_found": "yes",
        "loads": [load]
    }


# ─────────────────────────────────────────
# Call Logging
# ─────────────────────────────────────────
class CallLog(BaseModel):
    call_id: Optional[str] = None
    mc_number: Optional[str] = None
    load_id: Optional[str] = None
    carrier_name: Optional[str] = None
    agreed_rate: Optional[float] = None
    loadboard_rate: Optional[float] = None
    call_outcome: Optional[str] = None
    negotiation_outcome: Optional[str] = None
    carrier_sentiment: Optional[str] = None
    load_match_quality: Optional[str] = None
    negotiation_rounds: Optional[int] = None
    call_duration_seconds: Optional[int] = None
    timestamp: Optional[str] = None

@app.post("/calls/log")
def log_call(call: CallLog, x_api_key: str = Header(...)):
    verify_api_key(x_api_key)

    log = call.dict()
    log["timestamp"] = log.get("timestamp") or datetime.utcnow().isoformat()
    call_logs.append(log)

    return {"status": "logged", "total_calls": len(call_logs)}

@app.get("/calls")
def get_calls(x_api_key: str = Header(...)):
    verify_api_key(x_api_key)
    return {"calls": call_logs, "total": len(call_logs)}


# ─────────────────────────────────────────
# Health Check
# ─────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok", "service": "Acme Logistics API"}