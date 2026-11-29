# Testing Documentation — Drone Security Analyst Agent

## How to run the tests

```bash
python3 test_agent.py            # all tests, verbose
python3 -m unittest test_agent -v
```

No installs needed — Python standard library only (`unittest`, `sqlite3`,
`tempfile`). Every test processes the simulated day into a fresh temporary
database, so tests are independent of the main `drone_security.db` and of
each other.

## Result (real run, 28 November 2026)

```
Ran 42 tests in 1.688s
OK
```

**42 tests, 42 passed, 0 failed.** (Test times vary slightly run to run,
around 2 s — the dashboard tests start a real HTTP server.)

## What the tests cover

### Event logging (6 tests)

| Test | What it proves |
|---|---|
| `test_truck_logged_correctly` | Blue Ford F150 logged twice, at 07:30 and 12:00 |
| `test_empty_frame_produces_no_event` | Frame 3 (empty perimeter, 00:30) logs nothing |
| `test_all_frames_indexed` | All 27 frames are in the index |
| `test_total_events` | Exactly 22 events logged for the day |
| `test_second_sighting_is_noted` | Second F150 sighting is noted as "sighting #2" |
| `test_detector_does_not_invent_a_person` | "The courier motorbike is leaving" logs a vehicle only — no invented person |

### Alerts (7 tests)

| Test | What it proves |
|---|---|
| `test_alert_triggered_at_midnight` | Person at the main gate at 00:01 → HIGH "loitering" alert |
| `test_loitering_cooldown_suppresses_repeat` | Same person at 00:12 → no second alert (30-min cooldown) |
| `test_no_alert_for_daytime_person` | Gardener (09:15) and children (15:30) raise no alert |
| `test_unknown_vehicle_after_hours_alerts` | Unknown SUV at 21:05 → MEDIUM alert |
| `test_same_parked_suv_does_not_realert` | Same SUV still there at 23:30 → no second alert (180-min cooldown) |
| `test_person_near_garage_at_night_alerts` | Person near garage at 22:10 → HIGH alert |
| `test_total_alerts` | Exactly 3 alerts for the whole day |

### Index queries (5 tests)

| Test | What it proves |
|---|---|
| `test_query_by_object` | "dark SUV" returns exactly the 21:05 and 23:30 frames |
| `test_query_by_time_range` | 00:00–06:00 returns exactly 3 events |
| `test_query_by_location` | "main gate" returns exactly 11 events |
| `test_query_combined_filters` | Object + time filters combine correctly |
| `test_query_no_match_returns_empty` | Searching for "helicopter" returns nothing, no crash |

### Summary and Q&A (7 tests)

| Test | What it proves |
|---|---|
| `test_summary_mentions_truck_twice` | Summary states the F150 entered twice (07:30 and 12:00) |
| `test_summary_mentions_midnight_alert` | Summary includes the 00:01 loitering alert |
| `test_summary_counts` | Summary reports 27 frames, 22 objects, 3 alerts (2 HIGH) |
| `test_ask_how_many_times_truck_entered` | "How many times did the blue Ford F150 enter?" → "2 times" |
| `test_ask_what_objects` | Object list includes F150 (2) and person (3) |
| `test_ask_alerts` | Alert question lists all three alerts |
| `test_ask_unknown_question_gives_help` | An unanswerable question gets a list of answerable ones |

### Dynamic input — new frames the agent never saw (3 tests)

| Test | What it proves |
|---|---|
| `test_emergency_intruder_at_night` | A person climbing the gate at 03:00 → HIGH alert |
| `test_repeat_intruder_inside_cooldown_no_second_alert` | Same intruder at 03:10 → no second alert |
| `test_unseen_vehicle_type_is_detected` | An "unknown white pickup truck" at 23:30 → logged + MEDIUM alert |

### Persistence and helpers (2 tests)

| Test | What it proves |
|---|---|
| `test_events_survive_reopen` | Close the database, reopen it — 22 events and 3 alerts are still there |
| `test_is_night` | Night is 22:00–05:00 (21:05 is evening, not night) |

### Tracking (6 tests)

| Test | What it proves |
|---|---|
| `test_person_at_gate_is_one_track` | Person at 00:01 + 00:12 = one track, one HIGH alert |
| `test_f150_is_one_track` | F150 at 07:30 + 12:00 = one track, two sightings, no alerts |
| `test_suv_is_one_track_with_alert` | Dark SUV at 21:05 + 23:30 = one track, one MEDIUM alert |
| `test_sedan_two_visits_are_two_tracks` | Resident car at 08:00 and 16:45 = two tracks (gap over 6 hours) |
| `test_total_tracks` | 17 tracks in the day, 5 seen more than once |
| `test_ask_track_lists_subjects` | "Track the dark SUV" lists its two sightings and its alert |

### Dashboard (6 tests)

The dashboard tests start a real HTTP server on an ephemeral port and hit
it with real requests — the page and the API are tested, not mocked.

| Test | What it proves |
|---|---|
| `test_homepage_serves_dashboard` | `GET /` returns 200 and the patrol console page |
| `test_overview_matches_cli_numbers` | `/api/overview` reports 27 frames, 22 events, 3 alerts (2 HIGH) — the same numbers as the CLI |
| `test_frames_endpoint_has_alerts_on_frame_1` | `/api/frames` returns all 27 frames; frame 1 carries the HIGH loitering alert |
| `test_ask_endpoint_answers_from_index` | `/api/ask` answers "How many times did the blue Ford F150 enter?" with "2 times" |
| `test_events_endpoint_filters` | `/api/events?object=Ford F150` returns exactly the 07:30 and 12:00 events |
| `test_tracks_endpoint` | `/api/tracks` returns 17 tracks; the dark SUV track has 2 sightings and 1 alert |

## Manual QA — what I checked by hand

Beyond the automated tests, I ran the full day and the CLI by hand and
checked the outputs:

- `python3 drone_agent.py run` — 27 frames, 22 events, 3 alerts; the printed
  log matches the database row for row.
- `query --object "Ford F150"` — 2 events, 07:30 and 12:00.
- `query --from 00:00 --to 06:00` — 3 events (person ×2, dog ×1).
- `alerts` — exactly the three alerts, in time order.
- `ask` with all five supported question patterns — correct answers; an
  off-topic question ("What is the weather today?") returns the help list
  instead of a made-up answer.
- `python3 dashboard.py --port 8124` — homepage returns 200; `/api/overview`
  reports 27 frames, 22 events, 3 alerts (2 HIGH); `/api/frames` returns all
  27 frames with frame 1 carrying the HIGH alert; `/api/ask` answers the
  F150 question with "2 times"; `/api/events?location=main gate` returns
  11 events; an unknown path returns 404.

## Two real bugs found by testing (and fixed)

1. **Invented person.** The first run logged a person "courier" for the frame
   *"The courier motorbike is leaving the property"* — but nobody is in that
   frame, only the bike. Cause: the detector matched the word "courier"
   anywhere in the caption. Fix: the person rule now requires "courier on"
   (a person on a bike), so a lone motorbike logs only the vehicle.
   Locked in by `test_detector_does_not_invent_a_person`.
2. **Missed unknown vehicle.** Manual QA fed the agent a new frame — *"An
   unknown white pickup truck is parked in the driveway" (23:30)* — and
   nothing was logged: the detector only knew named vehicle types. Fix: a
   generic "truck" rule logs any unlisted truck as `pickup truck (unknown)`,
   which then correctly triggers the after-hours rule.
   Locked in by `test_unseen_vehicle_type_is_detected`.

Both fixes were verified against the full suite afterwards: the main day's
numbers did not change (27 frames, 22 events, 3 alerts) and all 42 tests pass.

## What is NOT tested (honest gaps)

- **Real video.** Perception is simulated captions; no test runs a vision
  model on pixels. The detector's keyword rules are only as good as the
  captions fed to them.
- **Scale.** The prototype was run on 27 frames. SQLite handles far more,
  but no load test was run.
- **Alert delivery.** Alerts are printed and stored; no SMS/push/email
  sending exists to test.
