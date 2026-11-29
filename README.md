<div align="center">

<img src="docs/banner.png" alt="FlytBase Drone Security Analyst Agent Banner" width="100%" />

<br />

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/Dependencies-Standard%20Library%20Only-0D9488?style=for-the-badge)](#quick-start)
[![Tests](https://img.shields.io/badge/Tests-42%2F42%20Passing-10B981?style=for-the-badge&logo=pytest&logoColor=white)](TESTING.md)
[![CI](https://img.shields.io/github/actions/workflow/status/manthnnnn/flytbase/ci.yml?branch=main&style=for-the-badge&label=CI)](https://github.com/manthnnnn/flytbase/actions)
[![Vercel](https://img.shields.io/badge/Deploy-Vercel%20Serverless-000000?style=for-the-badge&logo=vercel&logoColor=white)](https://vercel.com/new/clone?repository-url=https://github.com/manthnnnn/flytbase)

<br />

**A working Drone Security Analyst Agent prototype for a docked autonomous property drone.**<br />
Watches simulated video captions & live telemetry, tracks recurring subjects across the day, enforces cooldown-aware security rules, indexes every frame in SQLite for natural-language Q&A, and serves a FlytBase-branded Live Patrol Console.

<br />

[Overview](#overview) &bull;
[Patrol Timeline](#24-hour-patrol-timeline) &bull;
[Architecture](#system-architecture) &bull;
[Live Console & API](#live-patrol-console--api) &bull;
[Quick Start](#quick-start) &bull;
[Deploy to Vercel](#deploy-to-vercel) &bull;
[Tests](#testing--verification) &bull;
[Docs](#documentation--artifacts)

</div>

---

## Overview

A docked drone already flies the same property patrol every day—but nobody watches 24 hours of video. This agent watches it instead: it notices unusual activity at 2:00 AM, suppresses alert spam with per-rule cooldowns, links repeat sightings into unified tracks, and indexes every frame into SQLite so an owner can ask plain-English questions hours later.

Built by **Manthan Kadam** *(B.Sc. AI & ML, 2024–2027)* for the **FlytBase Agentic AI Engineer Assignment**.

### Key Capabilities

| Capability | What It Does | Verified Day Output |
|---|---|---|
| **See & Remember** | Joins each frame caption with altitude, battery, GPS, timestamp, and zone; parses structured detections (`type`, `label`, `confidence`). | **27 frames** watched, **22 objects** logged |
| **Alert Without Spam** | Evaluates data-driven rules (`ALERT_RULES`) with per-`(rule, location)` cooldowns so one lingering incident never floods alerts. | **3 alerts** raised (**2 HIGH**, **1 MEDIUM**) |
| **Cross-Frame Tracking** | Links detections sharing a label within `TRACK_GAP_MIN = 360` (6 hours) into a single subject track. | **17 tracks** total (**5** seen more than once) |
| **Searchable Frame Index** | Persists `frames`, `events`, `alerts`, and `tracks` in SQLite; supports exact filters + natural-language `ask()` & daily `summarize()`. | `"blue Ford F150 entered 2 times today"` |
| **Live Patrol Console** | FlytBase-themed web console (`dashboard.py` & Vercel `api/index.py`) with interactive SVG map, 27-frame replay, track timelines, and Q&A. | **6 HTTP endpoints**, 0 pip installs |

---

## 24-Hour Patrol Timeline

Every point below is generated directly from running `DroneSecurityAgent` across the 27 simulated frames (`00:01` to `23:55` IST):

<div align="center">
  <img src="docs/patrol-timeline.png" alt="24-Hour Drone Patrol Timeline and Telemetry Profile" width="100%" />
</div>

### Key Incidents & Tracks Captured

| Time | Zone | Event / Subject | System Outcome |
|---|---|---|---|
| `00:01` | `main gate` | Person standing near gate at night | **`ALERT [HIGH]`** — `loitering_night_gate` (Track #1 started) |
| `00:12` | `main gate` | Same person still looking around | Logged on Track #1 (`sighting #2`) — **suppressed by 30-min cooldown** |
| `06:10` & `06:25` | `main gate` → `garage` | White delivery van + driver | Logged on Track #3 (known delivery vehicle — no alert) |
| `07:30` & `12:00` | `garage` | Blue Ford F150 arrives & returns | Logged on Track #5 (`sighting #2`) — known vehicle |
| `08:00` & `16:45` | `main gate` | White sedan (resident car) | Correctly split into **2 tracks** (#6 & #11 — 8h 45m gap > 6h threshold) |
| `21:05` & `23:30` | `main gate` | Unknown dark SUV after hours | **`ALERT [MEDIUM]`** at `21:05` on Track #16; `23:30` **suppressed by 180-min cooldown** |
| `22:10` | `driveway` | Person walking near garage in the dark | **`ALERT [HIGH]`** — `person_night_garage` (Track #17) |

---

## System Architecture

<div align="center">
  <img src="architecture.png" alt="FlytBase Drone Security Analyst Agent System Architecture" width="76%" />
</div>

### Pipeline Flow

```mermaid
flowchart LR
    A["Docked Drone<br/>27 Frames + Telemetry"] --> B["Ingestion<br/>Join Caption + GPS/Alt/Batt"]
    B --> C["Perception<br/>detect_objects()"]
    C --> D1["Event Logger<br/>events table"]
    C --> D2["Alert Engine<br/>Rules + Cooldowns"]
    C --> D3["Subject Tracker<br/>6h Gap Linking"]
    D1 & D2 & D3 --> E[("SQLite Frame Index<br/>frames · events · alerts · tracks")]
    E --> F1["CLI & Q&A<br/>drone_agent.py"]
    E --> F2["Live Patrol Console<br/>dashboard.py / Vercel"]
```

### Security Alert Rules (`ALERT_RULES` in `drone_agent.py`)

| Rule ID | Severity | Trigger Condition | Cooldown |
|---|---|---|---|
| `loitering_night_gate` | **HIGH** | `person` detected at `main gate` between `22:00–05:00` | `30 min` |
| `person_night_garage` | **HIGH** | `person` detected at `garage` or `driveway` between `22:00–05:00` | `30 min` |
| `unknown_vehicle_after_hours` | **MEDIUM** | `vehicle` not in `KNOWN_VEHICLES` between `21:00–06:00` | `180 min` |

Known vehicles (`white sedan (resident car)`, `blue Ford F150`, `white delivery van`, `courier motorbike`, `delivery scooter`) never trigger the unknown-vehicle rule, and daytime activity (`gardener`, `children`, `courier`, `dog walker`) never triggers night rules.

---

## Live Patrol Console & API

The web console ([dashboard.py](dashboard.py)) runs entirely on Python's standard library (`http.server` + `sqlite3`) with a FlytBase-branded iOS frosted-glass UI:

- **Interactive Property Patrol Map** — SVG schematic (`main gate`, `driveway`, `garage`, `garden`, `perimeter`) with smooth drone movement and animated alert rings.
- **27-Frame Day Replay** — Play, pause, step (`‹` / `›`), scrub timeline, and adjust playback speed (`1×`, `2×`, `4×`).
- **Live Feed & Telemetry** — Frame VLM caption, color-coded detection chips (`person`, `vehicle`, `animal`), altitude, battery, and GPS coordinates.
- **Interactive Alerts & Tracked Subjects** — Click any alert or multi-sighting track card to jump the replay straight to that frame.
- **Filterable Events Log & Plain-English Q&A** — Search by object/location and query the SQLite index directly from the browser.

### REST API Endpoints

| Endpoint | Description |
|---|---|
| `GET /` | Serves the Live Patrol Console HTML page |
| `GET /api/overview` | Summary stats (`27` frames, `22` events, `3` alerts, `2` HIGH), multi-sighting tracks, object counts, and day summary |
| `GET /api/frames` | Full 27-frame timeline with joined detections and alerts |
| `GET /api/tracks` | All 17 tracked subjects with sighting timelines and linked alerts |
| `GET /api/events?object=&location=&from=&to=` | Filterable event index matching CLI `query` |
| `GET /api/ask?q=...` | Natural-language Q&A answered directly from the SQLite index |

---

## Quick Start

**Zero external dependencies.** Requires only Python 3.10+.

### Run Locally (Windows PowerShell / macOS / Linux)

```bash
# 1. Clone the repository
git clone https://github.com/manthnnnn/flytbase.git
cd flytbase

# 2. Process the simulated day into SQLite
python drone_agent.py run

# 3. Inspect alerts, tracked subjects, and daily summary
python drone_agent.py alerts
python drone_agent.py tracks
python drone_agent.py summary

# 4. Query the frame index & ask plain-English questions
python drone_agent.py query --object "Ford F150"
python drone_agent.py ask "How many times did the blue Ford F150 enter?"
python drone_agent.py ask "Track the dark SUV"

# 5. Launch the Live Patrol Console at http://localhost:8000
python dashboard.py

# 6. Run the full 42-test automated suite
python test_agent.py
```

<details>
<summary><strong>Expected CLI Output (Actual Run)</strong></summary>

```text
$ python drone_agent.py alerts
[HIGH] 00:01 main gate: Person loitering at main gate, 00:01.
[MEDIUM] 21:05 main gate: Unknown vehicle after hours at main gate, 21:05.
[HIGH] 22:10 driveway: Person near garage at night, 22:10.
(3 alert(s))

$ python drone_agent.py query --object "Ford F150"
07:30  garage      blue Ford F150 (vehicle) — First sighting today
12:00  garage      blue Ford F150 (vehicle) — Seen again today (sighting #2)
(2 event(s))

$ python drone_agent.py ask "How many times did the blue Ford F150 enter?"
The blue Ford F150 entered 2 times today.
```

</details>

On Linux/macOS/Git Bash, `./run_demo.sh` runs the full day, queries, tests, and dashboard smoke check in one command.

---

## Deploy to Vercel

This repository is pre-configured for serverless deployment on **Vercel**:

- [`api/index.py`](api/index.py) — Exposes `handler(DashboardHandler)` backed by an in-memory SQLite database (`build_agent(":memory:")`), avoiding read-only filesystem errors on serverless instances.
- [`vercel.json`](vercel.json) — Maps `/` and all `/api/*` endpoints (`/api/overview`, `/api/frames`, `/api/tracks`, `/api/events`, `/api/ask`) cleanly to `/api/index` while preserving query strings.

[![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https://github.com/manthnnnn/flytbase)

Or via Vercel CLI:

```bash
npm i -g vercel
vercel --prod
```

---

## Testing & Verification

All **42 automated tests** in [`test_agent.py`](test_agent.py) run in isolated temporary SQLite databases (no mocks on the dashboard—`TestDashboard` spins up a real `HTTPServer` on an ephemeral port and tests live HTTP responses):

| Test Suite | Count | Coverage |
|---|---|---|
| `TestEventLogging` | 6 | F150 sightings, empty frames, 27-frame indexing, detector precision |
| `TestAlerts` | 7 | Midnight HIGH alert, 30m/180m cooldowns, daytime safety, after-hours SUV |
| `TestIndexQueries` | 5 | Object, time-range, location, combined filters, empty query handling |
| `TestSummaryAndQA` | 7 | Daily summary counts, all Q&A patterns, safe fallback on unknown questions |
| `TestDynamicInputs` | 3 | Unseen emergency frames (3:00 AM intruder, unseen pickup truck detection) |
| `TestPersistence` | 2 | SQLite persistence across connection close/reopen, night-hour boundaries |
| `TestTracking` | 6 | 6-hour track linking, multi-visit splits, alert linkage |
| `TestDashboard` | 6 | Live HTTP checks for `/`, `/api/overview`, `/api/frames`, `/api/events`, `/api/ask`, `/api/tracks` |

Full test logs and two real bugs caught & fixed during QA are documented in [`TESTING.md`](TESTING.md).

---

## Repository Structure

```text
flytbase/
├── api/
│   └── index.py               # Vercel serverless entrypoint (in-memory SQLite)
├── docs/
│   ├── banner.png             # Repository hero banner
│   └── patrol-timeline.png    # 24h patrol & telemetry visualization
├── .github/workflows/
│   └── ci.yml                 # Automated CI: 42 tests + Vercel handler check
├── drone_agent.py             # Core pipeline: perception, tracking, alerts, SQLite index, Q&A, CLI
├── dashboard.py               # Live Patrol Console (HTML/CSS/JS + HTTP server)
├── simulation.py              # 27 simulated frames with VLM captions, telemetry & known vehicles
├── test_agent.py              # 42 automated unit & integration tests
├── vercel.json                # Vercel URL rewrites for root & /api/* routes
├── architecture.png           # System architecture diagram
├── make_diagram.py            # Regenerates architecture.png (requires matplotlib)
├── build_report.py            # Regenerates report.pdf from report.md (requires reportlab)
├── run_demo.sh                # One-command bash demo runner
├── ARCHITECTURE.md            # Detailed pipeline, schema & design decisions
├── TESTING.md                 # Full test matrix & QA findings
├── report.md / report.pdf     # Complete assignment report
└── voiceover_script.md        # Demo video voiceover script outline
```

---

## Honest Engineering Boundaries & AI Tooling

- **Simulated Perception**: No live vision model runs in this prototype. Each frame in [`simulation.py`](simulation.py) holds a VLM-style caption, and `detect_objects()` parses structured `(type, label, confidence)` detections from it. In production, only `detect_objects()` is swapped for **BLIP + CLIP** (or **YOLO-World**); all tracking, alerting, SQLite indexing, and UI code stay unchanged.
- **Confidence & Alert Delivery**: Detection confidence is a fixed `0.90` placeholder, and alerts are persisted in SQLite (`alerts` table) as the integration hook for SMS/push/Slack notifications.
- **AI-Assisted Workflow**: Built iteratively with AI coding assistants (Muse for initial pipeline/rules/test scaffolding; Antigravity for UI polish, Vercel serverless adaptation, automated verification, and documentation refinement). All architecture choices, rule tuning, bug fixes, and final verification were reviewed and tested directly.

---

## Documentation & Artifacts

- **[`ARCHITECTURE.md`](ARCHITECTURE.md)** — Pipeline walkthrough, SQLite schema, rule design, and trade-offs
- **[`TESTING.md`](TESTING.md)** — 42-test breakdown, manual QA checks, and bugs caught
- **[`report.pdf`](report.pdf)** ([`report.md`](report.md)) — Formal FlytBase AI Engineer assignment report
- **[`voiceover_script.md`](voiceover_script.md)** — Timestamped walkthrough script for the demo video
