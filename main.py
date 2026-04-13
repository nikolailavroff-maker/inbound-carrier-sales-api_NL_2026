from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from sqlalchemy import create_engine, Column, Integer, String, DateTime, Text
from sqlalchemy.orm import sessionmaker, declarative_base
import json
import os
from datetime import datetime, timedelta
from typing import Optional, List
from pydantic import BaseModel


def clean_empty_strings(data):
    if isinstance(data, dict):
        return {k: clean_empty_strings(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [clean_empty_strings(i) for i in data]
    elif data == "" or data == "null":
        return None
    return data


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

# --- Database setup ---
DATABASE_URL = os.getenv("DATABASE_PUBLIC_URL", "").strip()
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

if not DATABASE_URL:
    print("[startup] WARNING: DATABASE_URL is empty!", flush=True)
else:
    print(f"[startup] DATABASE_URL loaded, length: {len(DATABASE_URL)}", flush=True)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class CallRecord(Base):
    __tablename__ = "calls"
    id = Column(Integer, primary_key=True, autoincrement=True)
    call_id = Column(String, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)
    data = Column(Text, nullable=False)


Base.metadata.create_all(bind=engine)


# ─────────────────────────────────────────
# Pydantic Models — Nested Call Structure
# ─────────────────────────────────────────
class CallInfo(BaseModel):
    call_id: Optional[str] = None
    timestamp: Optional[str] = None
    duration_seconds: Optional[int] = None


class CarrierInfo(BaseModel):
    mc_number: Optional[str] = None
    fmcsa_status: Optional[str] = None


class LoadRequest(BaseModel):
    origin: Optional[str] = None
    destination: Optional[str] = None
    equipment_type: Optional[str] = None
    pickup_datetime: Optional[str] = None


class LoadMatch(BaseModel):
    load_found: Optional[str] = None
    load_id: Optional[str] = None
    loadboard_rate: Optional[float] = None
    delivery_datetime: Optional[str] = None
    weight: Optional[float] = None
    commodity_type: Optional[str] = None
    miles: Optional[float] = None
    notes: Optional[str] = None
    num_of_pieces: Optional[int] = None


class Negotiation(BaseModel):
    carrier_response: Optional[str] = None
    counter_offer_rate: Optional[float] = None
    agreed_rate: Optional[float] = None
    negotiation_rounds: Optional[int] = None
    discount_percentage: Optional[float] = None
    ceiling_rate: Optional[float] = None
    outcome: Optional[str] = None


class Analysis(BaseModel):
    call_outcome: Optional[str] = None
    carrier_sentiment: Optional[str] = None


class CallLog(BaseModel):
    call: Optional[CallInfo] = None
    carrier: Optional[CarrierInfo] = None
    load_request: Optional[LoadRequest] = None
    load_match: Optional[LoadMatch] = None
    negotiation: Optional[Negotiation] = None
    analysis: Optional[Analysis] = None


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

    if origin:
        origin_city = origin.lower().split(",")[0].strip()
        results = [
            l for l in results
            if origin_city in l["origin"].lower()
        ]

    if equipment_type:
        results = [
            l for l in results
            if equipment_type.lower() in l["equipment_type"].lower()
        ]

    if destination and destination.lower() not in ["unknown", "open", ""]:
        destination_city = destination.lower().split(",")[0].strip()
        dest_results = [
            l for l in results
            if destination_city in l["destination"].lower()
        ]
        if dest_results:
            results = dest_results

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
@app.post("/calls/log")
async def log_call(request: Request, x_api_key: str = Header(...)):
    verify_api_key(x_api_key)

    raw = await request.json()
    cleaned = clean_empty_strings(raw)
    call = CallLog(**cleaned)
    call_data = call.dict()

    call_id = None
    timestamp = datetime.utcnow()

    if call_data.get("call") and call_data["call"].get("call_id"):
        call_id = call_data["call"]["call_id"]
    if call_data.get("call") and call_data["call"].get("timestamp"):
        try:
            timestamp = datetime.fromisoformat(call_data["call"]["timestamp"])
        except Exception:
            pass

    db = SessionLocal()
    try:
        record = CallRecord(
            call_id=call_id,
            timestamp=timestamp,
            data=json.dumps(call_data)
        )
        db.add(record)
        db.commit()
        total = db.query(CallRecord).count()
        return {"status": "logged", "total_calls": total}
    finally:
        db.close()


@app.get("/calls")
def get_calls(x_api_key: str = Header(...)):
    verify_api_key(x_api_key)

    db = SessionLocal()
    try:
        records = db.query(CallRecord).order_by(CallRecord.timestamp.desc()).all()
        calls = [json.loads(r.data) for r in records]
        return {"calls": calls, "total": len(calls)}
    finally:
        db.close()


@app.delete("/calls/clear")
def clear_calls(x_api_key: str = Header(...)):
    verify_api_key(x_api_key)

    db = SessionLocal()
    try:
        db.query(CallRecord).delete()
        db.commit()
        return {"status": "cleared"}
    finally:
        db.close()


# ─────────────────────────────────────────
# Seed Mock Data
# ─────────────────────────────────────────
@app.post("/calls/seed")
async def seed_calls(request: Request, x_api_key: str = Header(...)):
    verify_api_key(x_api_key)

    raw = await request.json()
    cleaned = clean_empty_strings(raw)

    if not isinstance(cleaned, list):
        cleaned = [cleaned]

    db = SessionLocal()
    try:
        for item in cleaned:
            call = CallLog(**item)
            call_data = call.dict()
            call_id = None
            timestamp = datetime.utcnow()

            if call_data.get("call") and call_data["call"].get("call_id"):
                call_id = call_data["call"]["call_id"]
            if call_data.get("call") and call_data["call"].get("timestamp"):
                try:
                    timestamp = datetime.fromisoformat(call_data["call"]["timestamp"])
                except Exception:
                    pass

            record = CallRecord(
                call_id=call_id,
                timestamp=timestamp,
                data=json.dumps(call_data)
            )
            db.add(record)

        db.commit()
        total = db.query(CallRecord).count()
        return {"status": "seeded", "calls_added": len(cleaned), "total_calls": total}
    finally:
        db.close()


# ─────────────────────────────────────────
# Debug
# ─────────────────────────────────────────
@app.post("/calls/debug")
async def debug_call(request: Request, x_api_key: str = Header(...)):
    verify_api_key(x_api_key)
    body = await request.body()
    return {"raw_body": body.decode("utf-8")}


# ─────────────────────────────────────────
# Health Check
# ─────────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok", "service": "Acme Logistics API"}


# ─────────────────────────────────────────
# Dashboard
# ─────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
def dashboard():
    with open("dashboard.html") as f:
        return f.read()

