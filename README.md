<div align="center">

<img src="docs/banner.png" alt="FlytBase Drone Security Analyst Agent" width="100%" />

<br />

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Standard%20Library%20Only-0D9488?style=flat-square)](#quick-start)
[![Tests](https://img.shields.io/badge/Tests-42%2F42%20Passing-10B981?style=flat-square)](TESTING.md)
[![CI](https://img.shields.io/github/actions/workflow/status/manthnnnn/Drone-security-system/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/manthnnnn/Drone-security-system/actions)
[![Vercel Ready](https://img.shields.io/badge/Deploy-Vercel-000000?style=flat-square&logo=vercel&logoColor=white)](#deploy-to-vercel)

<p>
  <strong>An AI security analyst for a docked autonomous property drone.</strong><br />
  Watches daily patrol frames and telemetry, alerts only when something matters, tracks returning visitors, and lets the owner ask questions in plain English.
</p>

<p>
  <a href="#about-this-project">About</a> &middot;
  <a href="#how-it-works">How It Works</a> &middot;
  <a href="#24-hour-patrol-overview">Patrol Timeline</a> &middot;
  <a href="#live-patrol-console">Web Console</a> &middot;
  <a href="#quick-start">Quick Start</a> &middot;
  <a href="#deploy-to-vercel">Vercel</a> &middot;
  <a href="#project-files">Files</a>
</p>

</div>

---

## About This Project

Property owners with a docked security drone already have automated daily patrols—but nobody has time to review 24 hours of recorded footage, and basic motion detectors spam alerts every time a car or person lingers in frame.

**Drone Security Analyst Agent** solves this by turning raw patrol frames and drone telemetry (GPS, altitude, battery, timestamp, zone) into an intelligent, searchable security assistant:

- **Watches every frame & remembers context** — Logs every person, vehicle, and animal with exact time and location in a SQLite database.
- **Alerts without spamming** — Applies security rules (night loitering, person near garage, unknown vehicle after hours) with smart cooldowns so one lingering event raises **one** alert instead of repeated pings.
- **Tracks subjects across the day** — Links repeat sightings within 6 hours into a single track (e.g., separating a returning truck from a parked unknown SUV).
- **Answers plain-English questions** — Lets the owner query the day anytime via CLI, API, or the built-in web console (e.g., *"How many times did the blue Ford F150 enter?"*).

> Built by **Manthan Kadam** *(B.Sc. AI & ML, 2024–2027)* for the **FlytBase Agentic AI Engineer Assignment** using pure Python 3.10+ standard library (zero external installs).

---

## How It Works

1. **Ingest** — Pairs each simulated drone frame caption with live telemetry (`altitude`, `battery`, `lat/lon`, `time`, `location`).
2. **Detect** — Extracts structured objects (`person`, `vehicle`, `animal`) via `detect_objects()`.
3. **Analyze & Index** — Simultaneously logs events, evaluates cooldown-protected alert rules, links 6-hour subject tracks, and stores everything in SQLite (`frames`, `events`, `alerts`, `tracks`).
4. **Query & Visualize** — Powers both a CLI (`drone_agent.py`) and a FlytBase-themed Live Patrol Console (`dashboard.py` / Vercel).

<div align="center">
  <img src="architecture.png" alt="System Architecture Diagram" width="72%" />
</div>

### Security Alert Rules

| Rule | Severity | When It Triggers | Cooldown |
|---|---|---|---|
| `loitering_night_gate` | **HIGH** | `person` at `main gate` between `22:00–05:00` | `30 min` |
| `person_night_garage` | **HIGH** | `person` at `garage` or `driveway` between `22:00–05:00` | `30 min` |
| `unknown_vehicle_after_hours` | **MEDIUM** | Unknown `vehicle` between `21:00–06:00` | `180 min` |

Known vehicles (resident sedan, blue Ford F150, regular delivery vehicles) and daytime visitors (gardener, children, dog walker) are logged cleanly without false alerts.

---

## 24-Hour Patrol Overview

A full simulated day (**27 frames**, `00:01` to `23:55`) produces **22 logged objects**, **3 alerts** (2 HIGH, 1 MEDIUM), and **17 subject tracks** (5 seen more than once):

<div align="center">
  <img src="docs/patrol-timeline.png" alt="24-Hour Drone Patrol Timeline and Telemetry" width="100%" />
</div>

| Highlight | Time & Zone | What Happened |
|---|---|---|
| **Midnight Loitering** | `00:01` & `00:12` · `main gate` | Raised **1 HIGH alert** at `00:01`; `00:12` sighting linked to Track #1 and suppressed by 30-min cooldown. |
| **Returning Visitor** | `07:30` & `12:00` · `garage` | Blue Ford F150 logged twice on Track #5 (no alert—known vehicle). |
| **Separate Visits** | `08:00` & `16:45` · `main gate` | Resident white sedan split into 2 tracks (8h 45m gap > 6h linking window). |
| **After-Hours Incidents** | `21:05` (`main gate`) & `22:10` (`driveway`) | Unknown dark SUV raised **1 MEDIUM alert** (`23:30` suppressed by 180-min cooldown); night person raised **1 HIGH alert**. |

---

## Live Patrol Console

Run `python dashboard.py` to open the FlytBase-branded web dashboard at **http://localhost:8000**:

- **Interactive Patrol Map** — Visualizes all 5 zones (`main gate`, `driveway`, `garage`, `garden`, `perimeter`) with smooth drone movement and pulsing alert rings.
- **27-Frame Day Replay** — Play, pause, step through frames, scrub the timeline, and adjust replay speed (`1×`, `2×`, `4×`).
- **Alerts & Tracked Subjects** — Click any alert or multi-sighting track to jump directly to that frame.
- **Filterable Events Log & Q&A Box** — Search detections in real time or ask plain-English questions against the SQLite index.

<details>
<summary><strong>REST API Endpoints (6 routes)</strong></summary>

| Endpoint | Purpose |
|---|---|
| `GET /` | Live Patrol Console web UI |
| `GET /api/overview` | Day KPIs (`27` frames, `22` events, `3` alerts), multi-sighting tracks, object counts, and summary |
| `GET /api/frames` | All 27 frames with joined detections and alerts |
| `GET /api/tracks` | All 17 tracked subjects and timelines |
| `GET /api/events?object=&location=&from=&to=` | Filterable event index |
| `GET /api/ask?q=...` | Plain-English Q&A from SQLite |

</details>

---

## Quick Start

Requires **Python 3.10+** only — no `pip install` needed.

```bash
# 1. Clone the repo
git clone https://github.com/manthnnnn/Drone-security-system.git
cd Drone-security-system

# 2. Launch the Live Patrol Console (http://localhost:8000)
python dashboard.py

# 3. Run the 42-test automated suite
python test_agent.py
```

<details>
<summary><strong>CLI Commands & Sample Outputs</strong></summary>

```bash
python drone_agent.py run                                       # Process the 27-frame day
python drone_agent.py alerts                                    # List all 3 alerts
python drone_agent.py tracks                                    # List all 17 tracks
python drone_agent.py summary                                   # Print daily summary
python drone_agent.py query --object "Ford F150"                # Filter events by object
python drone_agent.py ask "How many times did the blue Ford F150 enter?"
```

```text
$ python drone_agent.py query --object "Ford F150"
07:30  garage      blue Ford F150 (vehicle) — First sighting today
12:00  garage      blue Ford F150 (vehicle) — Seen again today (sighting #2)
(2 event(s))

$ python drone_agent.py ask "How many times did the blue Ford F150 enter?"
The blue Ford F150 entered 2 times today.
```

On macOS / Linux / Git Bash, `./run_demo.sh` runs the full day, queries, tests, and dashboard check automatically.

</details>

---

## Deploy to Vercel

Pre-configured for serverless Python deployment via [`api/index.py`](api/index.py) (using in-memory SQLite for read-only serverless environments) and [`vercel.json`](vercel.json):

[![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https://github.com/manthnnnn/Drone-security-system)

---

## Project Files

```text
Drone-security-system/
├── drone_agent.py         # Core agent: perception, tracking, alert rules, SQLite index, Q&A, CLI
├── dashboard.py           # Live Patrol Console UI + local HTTP server
├── simulation.py          # 27 simulated patrol frames, telemetry, and known vehicles
├── test_agent.py          # 42 automated tests (logging, alerts, tracking, Q&A, live HTTP API)
├── api/index.py           # Vercel serverless handler
├── vercel.json            # Vercel route rewrites
├── .github/workflows/     # GitHub Actions CI (runs all 42 tests + Vercel handler check)
├── docs/                  # README banner & 24h patrol timeline chart
├── ARCHITECTURE.md        # Detailed design, schema & trade-offs (+ architecture.png)
├── TESTING.md             # Test matrix, manual QA & bug fixes
├── report.pdf             # Assignment write-up (generated from report.md)
└── voiceover_script.md    # Demo video walkthrough script
```

<details>
<summary><strong>Verification Summary — 42 / 42 Tests Passing</strong></summary>

All tests run against isolated temporary SQLite databases (and a real `HTTPServer` for dashboard endpoints):

- `TestEventLogging` (6) &bull; `TestAlerts` (7) &bull; `TestIndexQueries` (5) &bull; `TestSummaryAndQA` (7)
- `TestDynamicInputs` (3) &bull; `TestPersistence` (2) &bull; `TestTracking` (6) &bull; `TestDashboard` (6)

</details>

---

## Notes & Transparency

- **Simulated Perception**: Frame captions in [`simulation.py`](simulation.py) simulate VLM output (`confidence = 0.90` placeholder). In production, only `detect_objects()` swaps for **BLIP + CLIP** or **YOLO-World**—the tracking, alerting, SQLite index, and console remain unchanged.
- **AI Tooling**: Developed iteratively with AI coding assistants (Muse for initial pipeline/rules/test scaffolding; Antigravity for UI design, Vercel serverless packaging, CI setup, and verification), with every rule, bug fix, and test verified directly.
