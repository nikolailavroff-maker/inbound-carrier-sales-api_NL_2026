# Acme Logistics — Inbound Carrier Sales Automation

An AI-powered voice agent system that automates inbound carrier calls for freight brokerages. Built on the [HappyRobot](https://www.happyrobot.ai) platform with a FastAPI backend, PostgreSQL persistence, and a live analytics dashboard.

## Live Links

- **Dashboard**: [https://inbound-carrier-sales-apinl2026-production-e6d5.up.railway.app/](https://inbound-carrier-sales-apinl2026-production-e6d5.up.railway.app/)
- **API Health**: [https://inbound-carrier-sales-apinl2026-production-e6d5.up.railway.app/health](https://inbound-carrier-sales-apinl2026-production-e6d5.up.railway.app/health)

## How It Works

A carrier calls in and speaks with **Nico**, an AI sales rep. Nico handles the entire call autonomously:

1. **Verification** — Asks for the carrier's MC number and validates it against the FMCSA API
2. **Load requirements** — Gathers origin, destination, equipment type, and pickup timing
3. **Load matching** — Searches the load database and pitches the best match
4. **Negotiation** — Handles up to 3 rounds of rate negotiation with automated guardrails
5. **Booking** — Confirms the rate and transfers the carrier to a sales rep

Every call is logged with structured data — carrier info, load details, negotiation metrics, outcome classification, and sentiment analysis — feeding a real-time dashboard.

## Architecture

```
Carrier → HappyRobot (Nico) → FastAPI Backend → PostgreSQL
                                     ↓
                              Live Dashboard
```

- **HappyRobot** — Voice agent platform handling calls, extractions, classifications, and webhooks
- **FastAPI** — Backend API for load search, call logging, and dashboard serving
- **PostgreSQL** — Persistent storage on Railway
- **Dashboard** — Single-page HTML/JS app with Chart.js, served from the API

## API Endpoints

All endpoints require the `x-api-key` header.

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Live analytics dashboard |
| GET | `/loads` | Search load inventory by origin, destination, equipment, pickup date |
| POST | `/calls/log` | Log a completed call (used by HappyRobot POST webhook) |
| GET | `/calls` | Retrieve all call records |
| POST | `/calls/seed` | Bulk insert mock data |
| DELETE | `/calls/clear` | Clear all call records |
| GET | `/health` | Health check |

## Data Structure

Each call record uses a nested JSON structure:

```json
{
  "call": { "call_id", "timestamp", "duration_seconds" },
  "carrier": { "mc_number", "fmcsa_status" },
  "load_request": { "origin", "destination", "equipment_type", "pickup_datetime" },
  "load_match": { "load_found", "load_id", "loadboard_rate", "delivery_datetime", "weight", "commodity_type", "miles", "notes", "num_of_pieces" },
  "negotiation": { "carrier_response", "counter_offer_rate", "agreed_rate", "negotiation_rounds", "discount_percentage", "ceiling_rate", "outcome" },
  "analysis": { "call_outcome", "carrier_sentiment" }
}
```

## Negotiation Logic

- **Loadboard rate** — The opening offer pitched to the carrier
- **Ceiling rate** — Maximum Acme will pay, calculated as `loadboard_rate / 0.85`
- Nico can concede up to 3% in round 1, 8% in round 2, and up to the ceiling in round 3
- If no deal after 3 rounds, Nico walks away

## Classifiers

**Call outcome**: `booked`, `no_deal`, `carrier_ineligible`, `no_load_available`, `abandoned`

**Carrier sentiment**: `positive`, `neutral`, `frustrated`, `aggressive`, `confused`

**Negotiation outcome**: `accepted_first_offer`, `negotiated_deal`, `negotiated_no_deal`, `no_negotiation`

## Load Inventory

15 mock loads across major US cities (Chicago, Dallas, LA, Houston, Atlanta, Miami, Seattle, Denver, Nashville, Phoenix, Minneapolis, New York). Equipment types include dry van, reefer, and flatbed. Pickup dates span April 14–24, 2026.

## Setup

### Prerequisites

- Python 3.11+
- Docker (for containerised deployment)
- PostgreSQL database

### Local Development

```bash
git clone https://github.com/nikolailavroff-maker/inbound-carrier-sales-api_NL_2026.git
cd inbound-carrier-sales-api_NL_2026
pip install -r requirements.txt
uvicorn main:app --reload
```

### Environment Variables

Create a `.env` file in the project root (not committed to git):

```
ACME_API_KEY=your-api-key
DATABASE_URL=postgresql://user:password@host:port/database
```

### Seeding Mock Data

```bash
pip install requests python-dotenv
python seed.py
```

This inserts 25 realistic call records covering all outcomes, sentiments, and negotiation scenarios.

### Docker

```bash
docker build -t acme-logistics .
docker run -p 8000:8000 -e DATABASE_URL=postgresql://user:password@host:port/database -e API_KEY=your-api-key acme-logistics
```

### Reproducing the Deployment on Railway

This project is deployed on [Railway](https://railway.app). To reproduce the full deployment from scratch:

**Step 1 — Create a Railway account and project**

Go to [railway.app](https://railway.app) and sign up. Click "New Project" from the dashboard.

**Step 2 — Connect your GitHub repo**

Select "Deploy from GitHub repo" and connect this repository. Railway will detect the Dockerfile and begin building automatically.

**Step 3 — Add a PostgreSQL database**

Inside the same project, click "New" → "Database" → "PostgreSQL". Railway provisions the database instantly.

**Step 4 — Configure environment variables**

Go to your API service (not the Postgres service) → "Variables" tab. Add:

```
DATABASE_URL = <copy from Postgres service → Variables → DATABASE_PUBLIC_URL>
API_KEY = your-api-key
```

Important: copy the `DATABASE_PUBLIC_URL` (not `DATABASE_URL`) from the Postgres service variables, and paste the raw connection string — no quotes, no `${{}}` references.

**Step 5 — Generate a public domain**

Go to your API service → "Settings" → "Networking" → "Generate Domain". Railway will assign a public URL like `https://your-project-production-xxxx.up.railway.app`.

**Step 6 — Verify the deployment**

```bash
curl -H "x-api-key: your-api-key" https://your-domain.up.railway.app/health
```

Should return `{"status": "ok", "service": "Acme Logistics API"}`.

**Step 7 — Seed mock data**

Update `seed.py` with your deployment URL and API key in `.env`, then run:

```bash
pip install requests python-dotenv
python seed.py
```

**Step 8 — View the dashboard**

Open `https://your-domain.up.railway.app/` in a browser. The dashboard loads with all seeded data and auto-refreshes every 30 seconds.

### Connecting to HappyRobot

Once deployed, configure two webhooks in the HappyRobot workflow:

**GET webhook (load search)**
- URL: `https://your-domain.up.railway.app/loads`
- Query params: `origin`, `destination`, `equipment_type`, `pickup_datetime`
- Header: `x-api-key: your-api-key`

**POST webhook (call logging)**
- URL: `https://your-domain.up.railway.app/calls/log`
- Body: nested JSON from the Python script output
- Header: `x-api-key: your-api-key`
- Content-Type: `application/json`

## Project Structure

```
├── main.py              # FastAPI application
├── dashboard.html        # Live analytics dashboard
├── loads.json            # Load inventory (15 mock loads)
├── mock_data.json        # 25 mock call records for seeding
├── seed.py               # Script to seed mock data via API
├── requirements.txt      # Python dependencies
├── Dockerfile            # Container configuration
├── .env                  # Local environment variables (not committed)
└── .gitignore            # Git ignore rules
```

## Valid Test MC Numbers

| MC Number | FMCSA Status |
|-----------|-------------|
| 153563 | Eligible |
| 154408 | Eligible |
| 133655 | Eligible |
| 107295 | Eligible |
| 218911 | Eligible |
| 123456 | Eligible |
| 999999 | Eligible |
| 000000 | Ineligible |
| 111111 | Ineligible |
| 555555 | Ineligible |

## Test Scenarios

**Successful booking**: MC 153563, Chicago IL → Nashville TN, dry van, April 14 → matches LD-001 at $1,850

**Negotiation**: MC 154408, Dallas TX → Atlanta GA, reefer, April 15 → matches LD-002 at $3,200

**Ineligible carrier**: MC 000000 → FMCSA returns ineligible, call ends at verification

**No load available**: MC 999999, any origin/destination not in the database → no match found
