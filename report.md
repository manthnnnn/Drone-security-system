# Drone Security Analyst Agent — Assignment Report

**Manthan Arjun Kadam** — B.Sc. AI & ML (2024–2027), Dr. D. Y. Patil Arts,
Commerce and Science College, Pimpri, Pune (Savitribai Phule Pune University)
**Role:** Agentic AI Engineer, FlytBase (Pune)
**Date:** 28 November 2026 | **Deadline:** 30 November 2026, 12:28 am IST

## 1. Summary

I built a working prototype of a Drone Security Analyst Agent for a docked
drone monitoring one fixed property. The agent takes the drone's video and
telemetry, logs every object and event it sees, raises real-time security
alerts under a small set of rules, and stores every frame in a searchable
SQLite index — so the owner can ask "show all truck events" or "how many
times did the blue Ford F150 enter?" long after the day is over.

One simulated day was run end to end: 27 frames watched, 22 objects logged,
3 alerts raised (2 HIGH, 1 MEDIUM). The headline cases from the brief all
work: the blue Ford F150 is logged entering twice (07:30 and 12:00), and a
person loitering at the main gate at 00:01 raises a HIGH alert. The agent
also tracks subjects through the day: 17 tracks, 5 of them seen more than
once — the loitering person, the returning F150 and the unknown SUV that
stayed are each one track, not separate sightings. 42 automated tests pass,
including emergency scenarios with frames the agent had never seen, six
tracking tests and six tests that start the real dashboard server. The
dashboard (`dashboard.py`) shows the same day as a live patrol console —
patrol map, live feed, day replay, alerts, tracked subjects, events log and
an ask box — all served from the same SQLite index. Everything runs on the
Python standard library — no installs, no model downloads, no network.

## 2. Approach

The pipeline processes one frame at a time, in six steps:

1. **Docked drone** — patrols fixed locations (main gate, garage, driveway,
   garden, perimeter) and streams video frames plus telemetry (time,
   altitude, battery, GPS).
2. **Ingestion** — joins one frame's caption with its telemetry reading, so
   nothing is ever processed without its time and place attached.
3. **Perception** — the frame caption is turned into structured detections
   (object type, label, confidence) by `detect_objects()`. In this prototype
   the caption is the simulated VLM output; in production this one function
   is swapped for a real vision-language model.
4. **Event logging + alert engine** — every detection is stored with its time
   and place, and tested against the alert rules. Fired rules write to the
   alerts table and print immediately. A cooldown per (rule, location) stops
   one lingering situation from spamming the owner with repeat alerts.
5. **Frame index (SQLite)** — three tables (`frames`, `events`, `alerts`).
   The day is a database, not a log file.
6. **Query, Q&A and summary** — reads the index only: filter by object,
   time or place; answer plain-English questions; build the day summary.

The architecture diagram, database schema and full rule table are in
`ARCHITECTURE.md`.

## 3. Feature spec

**Value to property owners.** A docked drone already flies the same patrol
every day, but nobody watches 24 hours of video. This agent watches it
instead: it notices what a person would miss at 2 am, keeps a searchable
record of everything that happened, and only interrupts the owner when
something actually needs attention.

**Key requirements.**

1. See and remember — every frame is analysed and logged with time and place.
2. Alert only when it matters — fixed security rules with cooldowns, so one
   situation raises one alert.
3. Ask it anything later — every frame is indexed and queryable by time,
   object or place, with plain-English follow-up questions.

## 4. Results

### 4.1 The simulated day

27 frames from 00:01 to 23:55, covering all five patrol locations. The run
produced 22 logged events and 3 alerts:

| Time | Location | What happened | Outcome |
|---|---|---|---|
| 00:01 | main gate | Person standing at the gate at night | ALERT [HIGH]: Person loitering at main gate, 00:01. |
| 00:12 | main gate | Same person still at the gate | Logged only — 30-minute cooldown, no repeat alert |
| 01:05 | driveway | Stray dog crossing | Logged (animal, no alert) |
| 07:30 | garage | Blue Ford F150 parked | Logged — first sighting |
| 12:00 | garage | Blue Ford F150 spotted again | Logged — "Seen again today (sighting #2)" |
| 21:05 | main gate | Unknown dark SUV parked outside | ALERT [MEDIUM]: Unknown vehicle after hours at main gate, 21:05. |
| 22:10 | driveway | Person walking near the garage in the dark | ALERT [HIGH]: Person near garage at night, 22:10. |
| 23:30 | main gate | Same SUV still parked | Logged only — 180-minute cooldown, no repeat alert |

Daytime activity (delivery van, gardener, children, courier, dog walker,
food delivery rider) was logged and never alerted — exactly as intended.

### 4.2 The index works

```
$ python3 drone_agent.py query --object "Ford F150"
07:30  garage  blue Ford F150 (vehicle) — First sighting today
12:00  garage  blue Ford F150 (vehicle) — Seen again today (sighting #2)

$ python3 drone_agent.py ask "How many times did the blue Ford F150 enter?"
The blue Ford F150 entered 2 times today.

$ python3 drone_agent.py ask "What objects were in the video?"
Objects seen today:
- person: 3 time(s)   - white sedan (resident car): 2 time(s)
- white delivery van: 2 time(s)   - dog: 2 time(s)
- dark SUV (unknown): 2 time(s)   - courier motorbike: 2 time(s)
- blue Ford F150: 2 time(s)   - gardener, dog walker, delivery
  scooter, delivery rider, delivery driver, courier, children: 1 each
```

### 4.3 Day summary (bonus: video summarisation)

> Day summary — 27 frames watched, 22 objects logged, 3 alerts (2 HIGH).
> Night: a person loitered at the main gate at 00:01 and a dog crossed the
> driveway. Morning: deliveries and the resident car came and went. The blue
> Ford F150 entered twice today (07:30 and 12:00). Evening: an unknown SUV
> parked outside the gate at 21:05 and a person was near the garage at 22:10.
> Overall: a normal day with two night incidents that needed attention and
> one repeated visitor worth noting.

### 4.4 Testing

42 automated tests, all passing (about 2 seconds). They cover event
logging, every alert rule including both cooldowns, all four query filters,
the summary and Q&A, database persistence across reopening, and dynamic
input — brand-new frames the agent had never seen, including an emergency
(a person climbing the gate at 03:00, correctly HIGH alert) and an unseen
vehicle type (an unknown pickup truck at 23:30, correctly logged and
alerted). Six tracking tests check that the same subject is one track and
that two visits separated by more than 6 hours are two tracks. Six more
tests start the real dashboard server and check the page and every API
endpoint. Full details in `TESTING.md`.

### 4.5 The dashboard (owner console)

The CLI proves the logic; an owner would rather see a timeline, so the
prototype now ships a live patrol console (`dashboard.py`,
http://localhost:8000, standard library only). It rebuilds the day through
the agent and serves one page plus a small JSON API (`/api/overview`,
`/api/frames`, `/api/events`, `/api/ask`). The page shows a patrol map of
the property with the drone marker moving between the five locations and a
pulsing ring where an alert fired; a live feed panel with the current
frame's VLM caption, detected objects and telemetry; replay controls to
play, pause or scrub the whole day; an alerts panel where clicking an alert
jumps the replay to that frame; a filterable events log; an "Ask the agent"
box; and the day summary. Nothing on the page is invented — every number
comes from the SQLite index, and the dashboard tests check the page and
every endpoint against the same counts the CLI reports (27 frames, 22
events, 3 alerts).

### 4.6 Tracking — following subjects through the day

Logging sightings is not understanding them, so the agent tracks each
subject across frames. The rule is simple and stated in the code: the same
label seen again within 6 hours is the same track (`TRACK_GAP_MIN = 360`).
The day produces 17 tracks; 5 subjects were seen more than once:

| Track | Sightings | What it means |
|---|---|---|
| person (main gate) | 00:01, 00:12 | One loitering incident — 1 HIGH alert attached to the track |
| blue Ford F150 | 07:30, 12:00 | One vehicle that returned later in the day |
| dark SUV (unknown) | 21:05, 23:30 | One unknown vehicle that stayed — 1 MEDIUM alert attached |
| white delivery van | 06:10, 06:25 | One delivery: entered, then parked at the garage |
| courier motorbike | 13:20, 14:05 | One courier: waited at the gate, then left |

The resident car is correctly two tracks, not one: it left at 08:00 and
returned at 16:45, a gap of 8 hours 45 minutes, so those are two separate
visits. The dashboard's "Tracked subjects" panel shows these five tracks
with their timelines and alerts, and `python3 drone_agent.py tracks` lists
all 17. The summary and the Q&A use the same data ("Track the dark SUV"
lists its two sightings and its alert). In production this matching would
use appearance embeddings; at this scale the label the detector already
produced is the honest version of the same idea.

## 5. Assumptions

- **Perception is simulated.** Frames are text captions — the output a VLM
  would produce — not real pixels. No real model ran in this prototype.
- **One property, one day.** 27 frames, five fixed locations. The pipeline
  handles any number of frames, but it was only run on this day.
- **Night means 22:00–05:00** for the loitering rules; the unknown-vehicle
  rule uses 21:00–06:00. These are my choices, stated in the code, and easy
  to change.
- **Known vehicles are a fixed list** (resident car, blue Ford F150, regular
  deliveries). In production this list comes from the owner's app.
- **Detection confidence is a fixed placeholder (0.90).** A real model would
  supply its own confidence per detection.
- **Alerts are printed and stored**, not sent anywhere — the alerts table is
  the integration point for SMS/push later.
- **The Q&A answers a fixed set of question patterns** and offers help for
  anything else, instead of guessing.

## 6. Tools and configurations — why these choices

**Why a simulated VLM instead of CLIP or BLIP.** The assignment allows
simulated frames, and the work being judged here is the pipeline, the rules
and the index — not GPU inference. Running BLIP (captioning) or CLIP
(zero-shot classification) locally would need a large model download and a
GPU, and would add no new pipeline logic: the only function that changes is
`detect_objects()`, which would consume real model output instead of a
caption. I chose to be honest about that boundary rather than fake a model
run. In production I would use BLIP for frame captions plus CLIP for
zero-shot classification of the objects in them: BLIP because it writes the
kind of sentence a human operator can read, CLIP because it can classify
objects it was never trained on (a new vehicle type, a uniform) without
retraining. A detector such as YOLO-World would be the alternative if the
priority were bounding boxes and speed over descriptions.

**Why SQLite.** The brief's cross-domain ask is "queryable by time or
object". SQLite answers that with plain SQL, needs no server, and keeps the
whole day in one file. If the index later needs "find frames that look like
this one", the right move is a CLIP-embedding column on the frames table —
the schema and the query code keep the same shape.

**Why the standard library only.** Zero installs means the reviewer can run
it anywhere with one command. LangChain and FastAPI were considered and
rejected: this prototype has no API surface to serve, and an agent framework
would hide the logic that is meant to be read.

**Why rules as data.** Alert rules are dicts in a list, not hard-coded `if`
statements. Adding a rule means adding one dict; the engine, the cooldowns
and the tests all work unchanged.

## 7. What could be better without time constraints

- **A real VLM** (BLIP + CLIP) on real drone video, replacing
  `detect_objects()` — the pipeline is already shaped for it.
- **Appearance-based tracking** — match subjects by what they look like
  (embeddings), not just by label, so two different people are never merged
  into one track.
- **Richer video summarisation** — one sentence per patrol segment, not just
  per part of the day, and a clip of the key moments.
- **Alert delivery** — push/SMS to the owner from the alerts table, with an
  "acknowledge" flow so the same incident is never sent twice.
- **Multi-day context** — "the F150 has come every day this week" needs more
  than one day of history; the schema already supports it.
- **Embedding search** — CLIP vectors on frames for "find frames like this".
- **Confidence calibration** — real per-detection confidences, and a
  low-confidence review queue for the owner.

## 8. How AI tools assisted

This prototype was built with the help of an AI coding assistant (Muse, an
AI agent). It generated the first draft of the pipeline code, the alert-rule
structure and the test list, which made the build much faster than writing
everything by hand. I reviewed, corrected and tested every part myself: the
feature spec, the architecture, the alert rules and the design decisions are
mine, and the testing caught two real bugs the assistant's first draft had —
a frame that wrongly logged a person who was not there, and an unknown
vehicle type the detector silently missed. Both were fixed and locked in as
regression tests (see `TESTING.md`). No result in this report is invented:
every number comes from a run I actually did. The voiceover and the final
judgement in this report are my own words.

## 9. Submission checklist

- Private GitHub repo with this code, README, design artifacts, tests and
  this report; assignments@flytbase.com added as a contributor.
- Demo video (screen recording of the dashboard and `run_demo.sh`) with
  voiceover — script in `voiceover_script.md`.
- Submit via the FlytBase assignment link before Monday 30 November 2026,
  12:28 am IST.
