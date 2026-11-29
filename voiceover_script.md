# Demo Video — Voiceover Script Outline

**Total length:** about 5 minutes. **Format:** screen recording of the
dashboard (browser, http://localhost:8000) + the terminal (`run_demo.sh`) +
the architecture diagram, with your voiceover.
**Rule from FlytBase:** the video MUST have a voiceover — no silent video.

Read the lines in your own natural words if you prefer; the meaning matters
more than the exact wording. Speak slowly and clearly. Keep the browser and
the terminal full-screen, with the font big enough to read.

## 0:00–0:20 — Intro (dashboard, full screen)

> "Hi, I am Manthan Kadam. This is my Drone Security Analyst Agent, built for
> the FlytBase AI Engineer assignment. A docked drone watches one property
> every day, and this agent watches the video for the owner — it logs what it
> sees, raises alerts when something is wrong, and keeps every frame
> searchable. This is the patrol console the owner actually looks at."

## 0:20–0:50 — What it does (show `architecture.png`)

> "The pipeline has six steps. The drone streams video and telemetry. We join
> each frame with its time and place. Then perception turns the frame into
> structured detections — what object, and where. Detections go two places:
> the event log, and the alert engine. Everything lands in a SQLite index,
> and on top of that we can query, ask questions, and get a daily summary.
> The one thing to note: perception is simulated here. Each frame is a
> caption, the kind of output a vision model would produce. In production,
> only that one function changes — we plug in a real model like BLIP or CLIP.
> The rest of the pipeline stays exactly the same."

## 0:50–1:40 — The dashboard: replay the day (browser)

> "Let me replay one full day — 27 frames, from midnight to midnight. The
> map shows the drone moving between the five patrol locations: main gate,
> driveway, garage, garden, perimeter. Watch the first frame: one minute past
> midnight, a person at the main gate. That is a HIGH alert — person
> loitering at the main gate, 00:01 — and you can see the red pulse on the
> map. The next frame, the same person is still there, but there is no second
> alert. That is deliberate — one situation, one alert. There is a
> thirty-minute cooldown. During the day you see normal life: a delivery van,
> a gardener, children playing — all logged, none of them alerted. And here
> is the case from the brief: the blue Ford F150 at 07:30, and again at
> 12:00. The agent notes the second sighting. In the evening, an unknown dark
> SUV parks outside the gate at 21:05 — that is a MEDIUM alert, unknown
> vehicle after hours. And a person near the garage at 22:10 — HIGH alert
> again. Final count: 27 frames, 22 objects logged, 3 alerts."

## 1:40–2:30 — The dashboard: alerts, tracking, ask (browser)

> "Now the part I am most proud of — the video is a database, so I can ask it
> questions. Click any alert and the replay jumps straight to that frame.
> And the agent does not just log sightings, it follows subjects through the
> day. Look at tracked subjects: the person at the gate at 00:01 and 00:12
> is one track, one loitering incident. The dark SUV at 21:05 and 23:30 is
> one unknown vehicle that stayed, with its alert attached. The blue Ford
> F150 at 07:30 and 12:00 is one vehicle that came back. The resident car is
> two tracks, not one — it left at 08:00 and returned at 16:45, so those are
> two separate visits. The events log has everything, and I can filter it —
> show me all Ford F150 events, there are two, 07:30 and 12:00. Or ask in
> plain English: how many times did the blue Ford F150 enter? Two times.
> Track the dark SUV? Two sightings, and it raised one alert. What happened
> at the main gate? The full timeline. And the daily summary — one paragraph
> that tells the owner everything that mattered today."

## 2:30–3:10 — The CLI and the index (terminal, run `run_demo.sh`)

> "Underneath the dashboard it is the same agent, and it works from the
> terminal too. Run the day, query the index, list the alerts, ask the same
> questions — same answers, because both read the same SQLite database.
> Python standard library only, no installs, no downloads."

## 3:10–4:00 — Tests and honesty (terminal, run `python3 test_agent.py`)

> "I wrote 42 tests, and all 42 pass. They check the logging, every alert
> rule including both cooldowns, the tracking — same subject, one track, and
> two visits far apart as two tracks — the queries, the summary, and the
> questions. Six of them start the real dashboard server and check the page
> and every API endpoint. I also tested frames the agent had never seen — an
> intruder climbing the gate at 3 am, and a pickup truck the detector did not
> know. That test actually found a real bug: the first version missed the
> truck completely, so I fixed the detector and added a test for it. One more
> honest note: no real vision model runs here — the captions are simulated,
> and I say so in the README and the report. With more time I would plug in
> BLIP and CLIP, track subjects by what they look like instead of just by
> label, and send the alerts to the owner's phone."

## 4:00–4:20 — Close (show the README / file list)

> "The code is Python standard library only — no installs, no downloads. The
> README has the setup, the architecture, and the full submission details.
> Thank you for watching."

## Recording checklist

- [ ] Browser full-screen on the dashboard (http://localhost:8000), font big enough to read
- [ ] Terminal full-screen, font size 14 or bigger
- [ ] Start the dashboard first (`python3 dashboard.py`), then run `run_demo.sh` once before recording, so you know the timing
- [ ] Record in one take if you can; small pauses are fine, just keep talking
- [ ] Check the audio afterwards — your voice must be audible over the whole video
- [ ] Export as mp4, upload to Google Drive with "Anyone with the link can view"
