# Architecture — Drone Security Analyst Agent

![Architecture diagram](architecture.png)

## 1. The pipeline, one frame at a time

| Step | Component | Input → Output |
|---|---|---|
| 1 | **Docked drone** | Patrols fixed locations (main gate, garage, driveway, garden, perimeter). Streams video frames + telemetry (time, altitude, battery, GPS). |
| 2 | **Ingestion** | Joins one frame's caption with its telemetry reading into a single record. Nothing is processed without its time and place attached. |
| 3 | **Perception** (`detect_objects()`) | Frame caption → list of `(type, label, confidence)` detections. Simulated VLM in this prototype; swap for a real VLM in production. |
| 4a | **Event logger** | Every detection is written to the `events` table with frame number, timestamp and location. Repeat sightings are noted ("Seen again today (sighting #2)"). |
| 4b | **Alert engine** | Every detection is tested against the rule table (below). A fired rule writes to `alerts` and prints immediately. A cooldown per (rule, location) stops repeats of the same situation from re-alerting. |
| 4c | **Tracking** | Every detection is matched to a track: same label seen again within 6 hours is the same subject (`TRACK_GAP_MIN = 360` in `drone_agent.py`). The `tracks` table holds one row per subject with first/last seen, locations and sighting count; events carry the `track_id`. A real system would match on appearance embeddings; this prototype matches on the label the detector already produced. |
| 5 | **Frame index (SQLite)** | Three tables: `frames`, `events`, `alerts`. The whole day is a database, not a log file. |
| 6 | **Query, Q&A & summary** | Reads the index only. `query` filters by object/time/location; `ask` answers plain-English questions; `summarize` builds the day summary. |

## 2. Walkthrough — frame 1 (the midnight loitering case)

```
Frame 1 [00:01] main gate, alt 18m, batt 92%
  caption: "A person is standing near the main gate at night, facing the property."
  → detect_objects()  →  [{type: person, label: person, confidence: 0.90}]
  → events table       →  00:01, main gate, person, "First sighting today"
  → alert engine       →  rule loitering_night_gate matches:
                          person + night (00:01) + main gate
                       →  ALERT [HIGH]: "Person loitering at main gate, 00:01."
  → frames table       →  frame stored with telemetry
```

Frame 2 (00:12, same person still at the gate) logs a second event but the
alert rule is inside its 30-minute cooldown, so no second alert is raised.
That is a deliberate design decision: one situation, one alert.

## 3. Database schema

```sql
frames (
    frame_no    INTEGER PRIMARY KEY,
    timestamp   TEXT,      -- "HH:MM"
    location    TEXT,      -- main gate | garage | driveway | garden | perimeter
    caption     TEXT,      -- simulated VLM output for this frame
    altitude_m  REAL,
    battery_pct INTEGER,
    lat REAL, lon REAL
)

events (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    frame_no      INTEGER,
    timestamp     TEXT,
    location      TEXT,
    object_type   TEXT,    -- person | vehicle | animal
    object_label  TEXT,    -- e.g. "blue Ford F150"
    note          TEXT     -- "First sighting today" / "Seen again today (sighting #2)"
)

alerts (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    frame_no  INTEGER,
    timestamp TEXT,
    location  TEXT,
    severity  TEXT,        -- HIGH | MEDIUM
    rule_id   TEXT,        -- which rule fired
    message   TEXT         -- human-readable alert text
)
```

Why SQLite and not a vector database: the prototype's queries are exact
filters (by time, object, place), and SQLite answers those with plain SQL,
needs no server, and stores the data in one file the owner can open. If the
index later needs "find frames that *look like* this one", the right move is
to add an embeddings column (CLIP vectors) to `frames` — the tables and the
query code stay the same shape.

## 4. Alert rules

| Rule | Severity | Condition | Cooldown |
|---|---|---|---|
| `loitering_night_gate` | HIGH | person + 22:00–05:00 + main gate | 30 min |
| `person_night_garage` | HIGH | person + 22:00–05:00 + garage/driveway | 30 min |
| `unknown_vehicle_after_hours` | MEDIUM | vehicle not in known list + 21:00–06:00 | 180 min |

Rules are data (`ALERT_RULES` in `drone_agent.py`), not hard-coded `if`
statements — adding a rule means adding one dict, and the engine, the
cooldowns and the tests all work the same way. Known vehicles live in
`KNOWN_VEHICLES` in `simulation.py`; in production they would come from the
owner's app.

## 5. Design decisions (and what I did not do)

| Decision | Why | Alternative I rejected |
|---|---|---|
| One file for the agent core (`drone_agent.py`) | The whole pipeline fits in ~450 lines; one file is easier to read, explain on camera, and test than a package | Splitting into 6 modules — more files, no benefit at this size |
| Standard library only | Zero installs, runs anywhere, nothing to break on the reviewer's machine | LangChain / FastAPI — heavy, and this prototype has no API surface to serve |
| Simulated VLM (captions) | The assignment allows simulated frames; the real work being judged is the pipeline, the rules and the index. No GPU or model download was available or needed | Running CLIP/BLIP locally — honest, but would add a large download and GPU need for no extra pipeline logic; documented as the production swap |
| SQLite, not a log file | The brief's cross-domain ask is "queryable by time or object" — a database does that, a text log does not | JSON log file — simpler to write, but every question becomes a full scan |
| Rules as data with cooldowns | Alert spam is the classic failure of security systems; cooldowns are the fix, and data-driven rules are trivially extendable | One alert per detection — would have raised 2 loitering alerts and 2 SUV alerts for the same two situations |
| CLI, not a web UI | The deliverable is the pipeline and its outputs; a CLI shows them directly and records well on video | FastAPI + dashboard — nice, but the assignment asks for the agent, not a frontend |

**Update, 28 Nov 2026:** the dashboard now exists after all — `dashboard.py`
serves a live patrol console (section 6 below). It is still standard library
only (`http.server`, no FastAPI), and it is a presentation layer on top of
the same SQLite index: it adds no new logic, it only shows what the pipeline
already produced.

## 6. The dashboard (owner console)

`python3 dashboard.py` → http://localhost:8000. On start it rebuilds the
day through `DroneSecurityAgent`, then serves one self-contained page plus a
small JSON API:

| Endpoint | What it returns |
|---|---|
| `GET /` | The console: patrol map, live feed, replay, alerts, events log, ask box, summary |
| `GET /api/overview` | Counts (27 frames, 22 events, 3 alerts, 2 HIGH), object counts, alerts, summary |
| `GET /api/frames` | All 27 frames, each with its events and alerts (drives the replay) |
| `GET /api/tracks` | All 17 tracks, each with its timeline of events and any alerts it raised |
| `GET /api/events?object=&location=&from=&to=` | Filtered events, same filters as the CLI `query` |
| `GET /api/ask?q=...` | Plain-English answer from the index, same `ask()` as the CLI |

The page itself: a patrol map (SVG schematic of the property — main gate,
driveway, garage, garden, perimeter) with the drone marker moving between
locations and a pulsing ring where an alert fired; a live feed panel showing
the current frame's VLM caption, detection chips and telemetry (altitude,
battery, GPS); replay controls (play/pause, speed, scrub through all 27
frames); an alerts panel (click an alert to jump to that frame); a
"Tracked subjects" panel showing the 5 subjects seen more than once, each
with its timeline and any alerts it raised; a filterable events log; an
"Ask the agent" box; and the day summary. Every number on the
page comes from the database — the dashboard invents nothing. Five automated
tests start a real server and check the page and every endpoint
(`TestDashboard` in `test_agent.py`).
