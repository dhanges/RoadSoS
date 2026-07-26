#  RoadSOS

**AI-powered multi-agent coordination system that turns any bystander into a first responder in the critical minutes before help arrives.**
[ Description and Screenshots](https://docs.google.com/presentation/d/1RIhNJ3fH8z3ymIhzJGeumSANMDUzfeztCDvSf9RhHdw/edit?usp=sharing)

---

## The Problem

Road accidents remain one of the leading causes of preventable death globally. A critical but underaddressed factor in outcomes is the lack of **coordination, guidance, and support** in the window between incident and professional response.

- **Victims** lose survival odds with every minute of delayed or misinformed response. Responders often arrive with zero context, slowing triage on-site.
- **Bystanders** are present and willing to help, but paralyzed by panic and no structured way to act. A single emergency number gives no guidance, no confirmation, no coordination.

RoadSOS closes this gap: a structured AI layer that guides the bystander, captures an accurate emergency report in seconds, dispatches the right services with full context, and walks the bystander through first aid — all in parallel, without adding load to emergency lines.

## What It Does

- **Instant emergency numbers, no lookup.** Correct national emergency numbers (ambulance, police, fire, towing) are surfaced immediately from the bystander's GPS coordinates.
- **Guided assessment, not a blank form.** A branching questionnaire captures category, severity signals, and location in seconds. Deliberately deterministic, because a panicking bystander can't reliably self-rate an emergency's severity.
- **AI-generated emergency report.** GPT-4o (with vision, if a scene photo is provided) converts raw triage answers into a structured, bystander-editable report — including detecting vehicle condition from the photo to trigger towing dispatch.
- **Live dispatch, ranked and parallel.** The nearest available service per category is found via a Haversine distance query, dispatched by SMS with a structured incident report, and tracked for acceptance in real time — each category (ambulance, fire, police, towing) runs its own independent dispatch loop, so a slow police response never delays an ambulance.
- **First aid chat that reads the room.** A protocol-seeded agent guides the bystander step-by-step, already knowing everything from the triage form, and tracks stress and confusion signals from their messages turn by turn.
- **Responder accept/decline via signed links.** Each dispatched service gets a unique, time-limited link to accept or decline — creating an auditable chain of custody.
- **Works when the network doesn't.** A cached offline page lets a bystander with no data connection send a structured report over plain SMS, which triggers the full dispatch pipeline server-side.
- **Admin dashboard.** Incident trends, dispatch acceptance rates, and category breakdowns for road-safety decision-making.

## Architecture

RoadSOS runs three specialized agents behind a FastAPI backend, coordinated via the OpenAI Agents SDK. Three local MCP (Model Context Protocol) servers own all data access — no agent imports a database driver or Twilio client directly; every read/write goes through an MCP tool call.


| Agent | Responsibility |
|---|---|
| **Emergency Assessment (EA) Agent** | Processes triage answers + optional scene photo (GPT-4o vision) into a structured report; applies escalation rules (severity ≥ 8 adds police, victim count ≥ 4 escalates to MULTI) |
| **Dispatch Agent** | Ranks services by availability + Haversine distance + response time, generates per-service responder tokens, dispatches SMS, runs per-category acceptance-timer retry loops in parallel |
| **First Aid Agent** | Loads the category protocol, seeds the chat with the full report, guides the bystander one instruction at a time, tracks stress/confusion/condition signals per turn |

| MCP Server | Owns | Tools / Resources |
|---|---|---|
| **emergency-db** | MongoDB reports, PostgreSQL services | 6 tools, 2 resources |
| **dispatch** | SMS dispatch, acceptance timers, dispatch status | 7 tools |
| **firstaid** | Protocol documents, chat history, incident memory, system prompts | 5 tools, 2 resources, 1 prompt |

**Parallel execution:** the Orchestrator kicks off the pipeline as a background task (`asyncio.create_task`) and returns a report ID to the bystander immediately. Within the Dispatch Agent, each service category runs as its own `asyncio` coroutine via `asyncio.gather()` — a FIRE incident dispatches to Fire and Ambulance simultaneously, each finding and locking its own nearest responder independently.

## Auth & Security

- **Bystanders** verify via OTP (Twilio Verify) before submitting a report — no password to remember mid-emergency. On success, a JWT (role info embedded, 24-hour expiry) is issued as an httpOnly cookie. Every report is tied to a verified phone number, creating non-repudiation without slowing down a genuine emergency.
- **Responders** get a unique JWT scoped to exactly one report and one service, embedded in their SMS link, expiring in 2 hours. The backend checks the token's service ID against the URL parameter on every accept/decline, preventing token replay or cross-incident acceptance.
- **Admin access** is gated by an `is_admin` flag in the JWT, enforced both at the frontend (`ProtectedRoute`) and the API (`require_admin` dependency).

## Tech Stack

| Layer | Technology |
|---|---|
| AI orchestration | OpenAI Agents SDK |
| LLM — assessment + vision | GPT-4o |
| LLM — SMS drafting | GPT-4o-mini |
| Agent protocol | MCP (FastMCP) |
| Backend | FastAPI, async throughout (Python 3.11+) |
| Reports DB | MongoDB (motor) |
| Services DB | PostgreSQL (asyncpg) |
| OTP auth | Twilio Verify |
| Sessions | JWT (python-jose, bcrypt) |
| Frontend | React, react-router, Axios |
| Offline fallback | Vanilla HTML/JS + Service Worker (Cache API) |

## Key Engineering Decisions

- **Own data over external APIs.** The services directory lives in Postgres rather than being queried live from OpenStreetMap or Google Places, and country detection uses hardcoded bounding boxes instead of a geocoding API — zero external calls on the critical dispatch path, works offline server-side, adds no latency or per-request cost.
- **Per-category, not per-incident, locking.** Each service category locks independently the moment its first service accepts (tracked as a `locked_categories` array), rather than locking the whole incident. A MULTI incident can have ambulance, fire, and police all locking in parallel as each finds its responder — no category waits on another.
- **Polling over WebSockets.** The bystander's live status view polls every 5 seconds instead of holding a WebSocket open. For a dispatch context, 5-second latency is acceptable, and stateless polling is simpler to reason about and debug than managing reconnection logic — a deliberate trade of "impressive" for "reliable."
- **Offline SMS fallback, pipe-separated by design.** The cached offline page composes a structured, pipe-separated message rather than free text — parseable without any NLP, deterministic, and auto-composed so the bystander never has to type a format from memory. All the intelligence stays server-side; the phone just needs to send one SMS.
- **Two-track auth, sized to each role.** Bystanders get a 24-hour session since an incident — chatting with First Aid, tracking dispatch — can run long. Responders get a 2-hour, single-report-scoped token: enough time to view an alert, accept, and lock it under real conditions, short enough to limit exposure if a link is compromised. The expiry isn't a default; it's sized to the task each role actually needs to do.

## Getting Started

```bash
# Clone
git clone https://github.com/dhanges/RoadSOS.git
cd RoadSOS

# Backend
pip install -r requirements.txt
cp .env.example .env   # fill in the values below
uvicorn api:app --reload

# Frontend
cd frontend
npm install
npm start
```

**Environment variables:**

```shellscript
# Database
MONGO_URI=mongodb://localhost:27017/roadsos
PG_URL=postgresql://postgres:postgres@localhost/roadsos

# Twilio
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxx
TWILIO_VERIFY_SID=VAxxxxxxxxxxxxxxxx
TWILIO_FROM_NUMBER=+1xxxxxxxxxx

# JWT
BYSTANDER_JWT_SECRET=your-secret-here
RESPONDER_JWT_SECRET=your-secret-here
JWT_ALGORITHM=HS256
BYSTANDER_JWT_EXPIRY_HOURS=24
RESPONDER_JWT_EXPIRY_HOURS=2

# URLs
FRONTEND_URL=http://localhost:3000
REACT_APP_API_URL=http://localhost:8000
```

## Project Structure

```
roadsos/
├── api/                   # FastAPI routes
├── auth/                  # OTP verification (Twilio Verify) + JWT auth
├── db/                    # MongoDB + PostgreSQL access
├── mcp_servers/            # emergency-db, dispatch, firstaid
├── roadsos_agents/
│   ├── ea_agent.py         # Assessment agent
│   ├── dispatch_agent.py
│   └── firstaid_agent.py
├── tracer/                 # Observability / trace API
├── utils/
└── frontend/                # React app
```
