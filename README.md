# Drone Security Analyst Agent — FlytBase AI Engineer Assignment

A working prototype of a Drone Security Analyst Agent for a docked drone that
monitors one fixed property every day. The agent watches the drone's video and
telemetry, logs the objects and events it sees, raises real-time security
alerts, and stores every frame in a searchable index — so the owner can ask
"show all truck events" or "what happened at the main gate?" at any time.

Built by Manthan Kadam (B.Sc. AI & ML, 2024–2027) for the FlytBase Agentic AI
Engineer assignment. Deadline: 30 November 2026, 12:28 am IST.

---

## Feature spec

**Value to property owners:** a docked drone already flies the same patrol
every day, but nobody watches 24 hours of video. This agent watches it
instead — it notices the things a person would miss at 2 am, keeps a
searchable record of everything that happened, and only interrupts the owner
when something actually needs attention.

**Key requirements**

1. **See and remember.** Every frame is analysed for objects and events
   (vehicles, people, animals) and logged with its time and place.
2. **Alert only when it matters.** A fixed set of security rules fires
   real-time alerts (a person at the gate at midnight, an unknown vehicle
   after hours) — with cooldowns, so one lingering situation never spams the
   owner with the same alert.
3. **Ask it anything later.** Every frame is indexed in a database, so the
   owner can query by time, object or place, and ask follow-up questions in
   plain English.

**Tracking — the agent follows subjects through the day.** The same label
seen again within 6 hours is one track, not a new subject: the person at the
gate at 00:01 and 00:12 is one loitering incident, the dark SUV at 21:05 and
23:30 is one unknown vehicle that stayed, and the blue Ford F150 at 07:30
and 12:00 is one vehicle that returned. The day has 17 tracks, 5 of them
seen more than once. The resident car at 08:00 and 16:45 is correctly two
tracks — the gap is over 6 hours, so those are two separate visits. See
`drone_agent.py tracks` or the "Tracked subjects" panel on the dashboard.

## Quick start

No installs. Python 3.10+ standard library only.

```bash
python3 drone_agent.py run        # process the simulated day
python3 drone_agent.py alerts     # list the alerts
python3 drone_agent.py tracks     # tracked subjects: who came back, who stayed
python3 drone_agent.py summary    # one-paragraph day summary
python3 drone_agent.py query --object "Ford F150"
python3 drone_agent.py ask "How many times did the blue Ford F150 enter?"
python3 dashboard.py              # live patrol console at http://localhost:8000
python3 test_agent.py             # run the 42 tests
```

`run_demo.sh` runs the whole demo in one go (day + queries + tests +
dashboard check) — handy while recording the demo video.

## The dashboard — live patrol console

`python3 dashboard.py` opens a web console at
**http://localhost:8000** — the same agent, shown the way an owner would
want to see it. No installs, standard library only.

- **Patrol map** — a schematic of the property (main gate, driveway,
  garage, garden, perimeter) with the drone marker moving between
  locations, and a pulsing ring wherever an alert fired.
- **Live feed** — the current frame's VLM caption, the objects detected in
  it, and live telemetry (altitude, battery, GPS).
- **Replay the day** — play, pause, change speed, or scrub through all 27
  frames, 00:01 to 23:55.
- **Alerts** — all 3 alerts with severity colours; click one to jump the
  replay to that exact frame.
- **Tracked subjects** — the 5 subjects seen more than once, each with its
  full timeline and any alerts it raised; click one to jump to its first
  sighting.
- **Events log** — every logged object, filterable by object or location.
- **Ask the agent** — type a plain-English question, get the answer from
  the index, right in the page.
- **Day summary** — the same summary the CLI prints.

Every number on the page comes from the SQLite index the pipeline built —
the dashboard invents nothing. API: `/api/overview`, `/api/frames`,
`/api/events`, `/api/ask` (see `ARCHITECTURE.md`, section 6).

## What the prototype actually did (real output)

One simulated day: **27 frames, 22 objects logged, 3 alerts (2 HIGH).**

```
!! ALERT [HIGH]:   Person loitering at main gate, 00:01.
!! ALERT [MEDIUM]: Unknown vehicle after hours at main gate, 21:05.
!! ALERT [HIGH]:   Person near garage at night, 22:10.
```

And the repeated-visitor case from the brief works too:

```
$ python3 drone_agent.py query --object "Ford F150"
07:30  garage  blue Ford F150 (vehicle) — First sighting today
12:00  garage  blue Ford F150 (vehicle) — Seen again today (sighting #2)

$ python3 drone_agent.py ask "How many times did the blue Ford F150 enter?"
The blue Ford F150 entered 2 times today.
```

Full results, test list and verification are in `TESTING.md`. The full write-up
is in `report.pdf` (and `report.md`).

## How it works

```
Drone (video + telemetry)
   -> Ingestion (join frame + telemetry)
   -> Perception: simulated VLM caption -> detect_objects()
   -> Event Logger  +  Alert Engine (rules + cooldowns)
   -> SQLite Frame Index (frames / events / alerts)
   -> Query, Q&A & Daily Summary
```

See `ARCHITECTURE.md` and `architecture.png` for the full diagram, the
database schema and the rule table.

### Alert rules

| Rule | Severity | Fires when | Cooldown |
|---|---|---|---|
| `loitering_night_gate` | HIGH | Person at the main gate, 22:00–05:00 | 30 min |
| `person_night_garage` | HIGH | Person at the garage/driveway, 22:00–05:00 | 30 min |
| `unknown_vehicle_after_hours` | MEDIUM | Unknown vehicle, 21:00–06:00 | 180 min |

Known vehicles (resident car, blue Ford F150, regular deliveries) never trigger
the unknown-vehicle rule. Daytime people (gardener, children, courier, dog
walker) never trigger a night rule.

## Project layout

| File | What it is |
|---|---|
| `drone_agent.py` | The agent: perception, event logging, alert engine, SQLite index, Q&A, CLI |
| `dashboard.py` | Live patrol console: patrol map, live feed, day replay, alerts, events log, ask box — standard library only |
| `simulation.py` | The simulated day: 27 frames with captions + telemetry, known vehicles |
| `test_agent.py` | 42 tests (event logging, alerts, tracking, queries, summary/Q&A, persistence, dashboard) |
| `architecture.png` / `ARCHITECTURE.md` | Design artifacts: diagram, data flow, DB schema, rules |
| `TESTING.md` | Testing documentation: what was tested, real results |
| `report.pdf` / `report.md` | The assignment report |
| `voiceover_script.md` | Script outline for the demo video |
| `make_diagram.py` | Regenerates `architecture.png` (needs matplotlib) |
| `build_report.py` | Regenerates `report.pdf` (needs reportlab, see below) |
| `run_demo.sh` | One-command demo: day + queries + tests |

## Honest note on simulated perception

There is no real vision model in this prototype, and nothing here pretends
there is. Each frame is a text caption — exactly the output a vision-language
model would produce — and `detect_objects()` turns that caption into
structured detections. In production, only that one function is swapped for a
real model (BLIP for captioning + CLIP for zero-shot classification, or a
detector such as YOLO-World). Everything downstream consumes (object,
confidence) pairs, so the pipeline does not change. The confidence stored per
detection (0.90) is a fixed placeholder; a real model would supply its own.
The report explains why CLIP/BLIP were not run here: no GPU and no model
download in a prototype whose real work is the pipeline, the rules and the
index — and the assignment itself allows simulated frames.

## AI tools used

This prototype was built with the help of an AI coding assistant (Muse, an
AI agent). It generated the first draft of the pipeline code, the alert-rule
structure and the test list, and I (Manthan) reviewed, corrected and tested
every part — including catching and fixing a real detector bug the first run
exposed (a "courier motorbike" frame was wrongly logging a person). The
feature spec, the architecture, the alert rules and the design decisions are
mine; the assistant sped up the typing, not the thinking. Details and the
full story are in `report.pdf`, section 7.

## Demo video

Record a screen recording of the dashboard (open http://localhost:8000 in
the browser) and the terminal (`run_demo.sh`), and talk over it. The full
script outline — what to show, what to say, in what order — is in
`voiceover_script.md`. The video **must** have a voiceover.

## Submission checklist (my steps, not done by the agent)

- [ ] Create a **private** GitHub repo, upload everything in this folder
- [ ] Add **assignments@flytbase.com** as a contributor to the repo
- [ ] Record the demo video with voiceover (`voiceover_script.md`)
- [ ] Submit via https://eval.lifeatflytbase.com/assignment/67f37bb9-0637-4c10-86bc-ada13ce2f27c
      before **Monday 30 November 2026, 12:28 am IST**
- [ ] Attach the video link and `report.pdf` with the submission

## Limitations (stated plainly)

- Perception is simulated (captions, not pixels) — see the note above.
- One fixed property, one simulated day, 27 frames. The pipeline handles any
  number of frames, but it has only been run on this day.
- Alerts are printed and stored, and shown live on the dashboard — but not
  sent anywhere (no SMS/push integration in the prototype — the alert rows
  in SQLite are the integration point).
- The Q&A answers only the question patterns in `ask()`; anything else gets
  a list of questions it can answer.
