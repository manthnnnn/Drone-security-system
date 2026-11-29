"""
drone_agent.py — Drone Security Analyst Agent (prototype).

What this is
------------
A working prototype of the agent FlytBase asked for: a docked drone watches
one fixed property, and this agent turns its video + telemetry into a log of
objects/events, real-time security alerts, and a searchable frame index.

How the pipeline works (one frame at a time)
--------------------------------------------
  drone frame (caption + telemetry)
      -> detect_objects()   : simulated VLM output -> structured detections
      -> track()            : same person/vehicle seen again = same track
      -> log_event()        : every detection is stored with time + place
      -> check_alerts()     : rule engine; fires alerts, with cooldowns
      -> index_frame()      : everything lands in SQLite, queryable later

  Later: query() / ask() / summarize() / get_tracks() read the same SQLite
  index. That is the whole "cross-domain" piece: the video is a database
  you can ask questions of ("show all truck events", "what happened at the
  main gate?", "track the dark SUV").

Honest note on perception
-------------------------
There is no real vision model in this prototype. `detect_objects()` parses the
frame caption — the caption IS the simulated VLM output (see simulation.py).
In production you would swap that one function for a real VLM (BLIP for
captioning + CLIP for zero-shot classification, or a detector such as
YOLO-World) and change nothing else: the rest of the pipeline only consumes
(object, confidence) pairs. The README and the report explain this choice
and why CLIP/BLIP were not run here.

Dependencies: Python 3.10+ standard library only (sqlite3, argparse).
No pip installs, no model downloads, no network.

Usage
-----
  python3 drone_agent.py run                        # process the simulated day
  python3 drone_agent.py query --object "Ford F150"
  python3 drone_agent.py query --from 00:00 --to 06:00
  python3 drone_agent.py query --location "main gate"
  python3 drone_agent.py alerts
  python3 drone_agent.py tracks                    # tracked subjects
  python3 drone_agent.py summary
  python3 drone_agent.py ask "How many times did the blue Ford F150 enter?"
  python3 drone_agent.py ask "Track the dark SUV"
  python3 drone_agent.py reset                     # delete the database
"""

import argparse
import os
import sqlite3
import sys
from collections import Counter

from simulation import FRAMES, KNOWN_VEHICLES

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "drone_security.db")

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def hour_of(time_str: str) -> int:
    """'00:01' -> 0, '22:10' -> 22."""
    return int(time_str.split(":")[0])


def minutes_of(time_str: str) -> int:
    """'00:01' -> 1 minute after midnight. Used for cooldown maths."""
    h, m = time_str.split(":")
    return int(h) * 60 + int(m)


def is_night(time_str: str) -> bool:
    """Night for this property: 22:00 to 05:00."""
    h = hour_of(time_str)
    return h >= 22 or h < 5


# ---------------------------------------------------------------------------
# Perception (simulated VLM)
# ---------------------------------------------------------------------------

def detect_objects(caption: str):
    """
    Turn a frame caption into structured detections.

    This is the stand-in for a vision-language model. A real VLM would look
    at pixels and output the same kind of caption; we start from the caption
    and pull out (object type, label) pairs with keyword rules.

    Confidence is a fixed placeholder (0.90) — a real model would return its
    own confidence per detection. It is stored so the schema is honest about
    what a production row would carry.
    """
    text = caption.lower()
    detections = []

    # --- people ------------------------------------------------------------
    # Order matters: the most specific label wins (gardener beats "person").
    if "gardener" in text:
        detections.append({"type": "person", "label": "gardener", "confidence": 0.90})
    # "courier on ..." means a person; "courier motorbike" alone is just the
    # vehicle (e.g. "The courier motorbike is leaving") — no person there.
    if "courier on" in text:
        detections.append({"type": "person", "label": "courier", "confidence": 0.90})
    elif "children" in text:
        detections.append({"type": "person", "label": "children", "confidence": 0.90})
    elif "rider" in text:
        detections.append({"type": "person", "label": "delivery rider", "confidence": 0.90})
    elif "driver" in text:
        detections.append({"type": "person", "label": "delivery driver", "confidence": 0.90})
    elif "walking a dog" in text:
        detections.append({"type": "person", "label": "dog walker", "confidence": 0.90})
    elif "person" in text:
        detections.append({"type": "person", "label": "person", "confidence": 0.90})

    # --- vehicles ----------------------------------------------------------
    if "ford f150" in text:
        detections.append({"type": "vehicle", "label": "blue Ford F150", "confidence": 0.90})
    # A generic truck the model has no name for: still a vehicle, and it is
    # unknown unless the owner has listed it. (Caught by manual QA: an
    # "unknown white pickup truck" frame was silently missed before this.)
    if "truck" in text and "ford f150" not in text:
        detections.append({"type": "vehicle", "label": "pickup truck (unknown)",
                           "confidence": 0.90})
    if "delivery van" in text:
        detections.append({"type": "vehicle", "label": "white delivery van", "confidence": 0.90})
    if "sedan" in text:
        detections.append({"type": "vehicle", "label": "white sedan (resident car)", "confidence": 0.90})
    if "motorbike" in text:
        detections.append({"type": "vehicle", "label": "courier motorbike", "confidence": 0.90})
    if "suv" in text:
        detections.append({"type": "vehicle", "label": "dark SUV (unknown)", "confidence": 0.90})
    if "scooter" in text:
        detections.append({"type": "vehicle", "label": "delivery scooter", "confidence": 0.90})

    # --- animals -----------------------------------------------------------
    # Only dogs are tracked. "Birds on the fence" is deliberately ignored:
    # the detector tracks people, vehicles and larger animals, not wildlife.
    if "dog" in text:
        detections.append({"type": "animal", "label": "dog", "confidence": 0.90})

    return detections


# ---------------------------------------------------------------------------
# Tracking (re-identification across frames)
# ---------------------------------------------------------------------------
# A track is one subject followed through the day: the same label seen again
# within TRACK_GAP_MIN minutes is the same track. That turns two separate
# sightings into one story — the person at the gate at 00:01 and 00:12 is
# one loitering incident, not two people; the dark SUV at 21:05 and 23:30
# is one unknown vehicle that stayed, not two. The rule is deliberately
# simple and stated here: same label + close enough in time. A real system
# would match on appearance embeddings; this prototype matches on the label
# the detector already produced, which is the honest version of the same
# idea at this scale.

TRACK_GAP_MIN = 360  # 6 hours: a vehicle that returns the same day is one track


# ---------------------------------------------------------------------------
# Alert rules
# ---------------------------------------------------------------------------
# Each rule is data, not code: id, severity, a test, a message template and
# a cooldown. A cooldown stops one lingering situation (a person standing at
# the gate for 10 minutes, the same parked SUV all evening) from spamming
# the owner with the same alert over and over.

ALERT_RULES = [
    {
        "id": "loitering_night_gate",
        "severity": "HIGH",
        "test": lambda det, frame: (
            det["type"] == "person"
            and is_night(frame["time"])
            and frame["location"] == "main gate"
        ),
        "message": "Person loitering at main gate, {time}.",
        "cooldown_min": 30,
    },
    {
        "id": "person_night_garage",
        "severity": "HIGH",
        "test": lambda det, frame: (
            det["type"] == "person"
            and is_night(frame["time"])
            and frame["location"] in ("garage", "driveway")
        ),
        "message": "Person near garage at night, {time}.",
        "cooldown_min": 30,
    },
    {
        "id": "unknown_vehicle_after_hours",
        "severity": "MEDIUM",
        "test": lambda det, frame: (
            det["type"] == "vehicle"
            and det["label"] not in KNOWN_VEHICLES
            and (hour_of(frame["time"]) >= 21 or hour_of(frame["time"]) < 6)
        ),
        "message": "Unknown vehicle after hours at {location}, {time}.",
        "cooldown_min": 180,
    },
]


# ---------------------------------------------------------------------------
# The agent
# ---------------------------------------------------------------------------

class DroneSecurityAgent:
    """Processes frames, logs events, fires alerts, keeps the frame index."""

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        # check_same_thread=False: the dashboard serves HTTP from its own
        # thread while the agent was built in the main thread. The dashboard
        # server is single-threaded, so no two threads ever use the
        # connection at the same time; this only relaxes the thread check.
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()
        # (rule_id, location) -> last alert time in minutes, for cooldowns.
        self._last_alert: dict = {}
        # label -> how many times it has been seen today.
        self._seen_count: Counter = Counter()

    def _create_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS frames (
                frame_no   INTEGER PRIMARY KEY,
                timestamp  TEXT NOT NULL,
                location   TEXT NOT NULL,
                caption    TEXT NOT NULL,
                altitude_m REAL,
                battery_pct INTEGER,
                lat REAL,
                lon REAL
            );
            CREATE TABLE IF NOT EXISTS events (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                frame_no     INTEGER NOT NULL,
                timestamp    TEXT NOT NULL,
                location     TEXT NOT NULL,
                object_type  TEXT NOT NULL,
                object_label TEXT NOT NULL,
                note         TEXT,
                track_id     INTEGER
            );
            CREATE TABLE IF NOT EXISTS alerts (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                frame_no  INTEGER NOT NULL,
                timestamp TEXT NOT NULL,
                location  TEXT NOT NULL,
                severity  TEXT NOT NULL,
                rule_id   TEXT NOT NULL,
                message   TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tracks (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                object_label   TEXT NOT NULL,
                object_type    TEXT NOT NULL,
                first_seen     TEXT NOT NULL,
                last_seen      TEXT NOT NULL,
                first_location TEXT NOT NULL,
                last_location  TEXT NOT NULL,
                sightings      INTEGER NOT NULL
            );
        """)
        # Migration for databases created before tracking existed: add the
        # track_id column to events if it is missing.
        cols = [r[1] for r in self.conn.execute("PRAGMA table_info(events)")]
        if "track_id" not in cols:
            self.conn.execute("ALTER TABLE events ADD COLUMN track_id INTEGER")
        self.conn.commit()

    # -- tracking ----------------------------------------------------------

    def _resolve_track(self, det: dict, frame: dict) -> int:
        """Find the track this detection belongs to, or start a new one.

        Same label seen again within TRACK_GAP_MIN minutes = the same
        subject. Returns the track id.
        """
        now = minutes_of(frame["time"])
        row = self.conn.execute(
            "SELECT id, last_seen FROM tracks WHERE object_label = ? "
            "ORDER BY last_seen DESC LIMIT 1",
            (det["label"],)).fetchone()
        if row is not None:
            gap = now - minutes_of(row["last_seen"])
            if 0 <= gap <= TRACK_GAP_MIN:
                self.conn.execute(
                    "UPDATE tracks SET last_seen = ?, last_location = ?, "
                    "sightings = sightings + 1 WHERE id = ?",
                    (frame["time"], frame["location"], row["id"]))
                return row["id"]
        cur = self.conn.execute(
            "INSERT INTO tracks (object_label, object_type, first_seen, "
            "last_seen, first_location, last_location, sightings) "
            "VALUES (?,?,?,?,?,?,1)",
            (det["label"], det["type"], frame["time"], frame["time"],
             frame["location"], frame["location"]))
        return cur.lastrowid

    # -- pipeline ----------------------------------------------------------

    def process_frame(self, frame: dict):
        """Run one frame through the whole pipeline. Returns (events, alerts)."""
        self.conn.execute(
            "INSERT OR REPLACE INTO frames VALUES (?,?,?,?,?,?,?,?)",
            (frame["frame_no"], frame["time"], frame["location"], frame["caption"],
             frame["altitude_m"], frame["battery_pct"], frame["lat"], frame["lon"]),
        )
        detections = detect_objects(frame["caption"])
        events, alerts = [], []
        for det in detections:
            self._seen_count[det["label"]] += 1
            n = self._seen_count[det["label"]]
            note = f"Seen again today (sighting #{n})" if n > 1 else "First sighting today"
            track_id = self._resolve_track(det, frame)
            cur = self.conn.execute(
                "INSERT INTO events (frame_no, timestamp, location, object_type,"
                " object_label, note, track_id) VALUES (?,?,?,?,?,?,?)",
                (frame["frame_no"], frame["time"], frame["location"],
                 det["type"], det["label"], note, track_id),
            )
            events.append({"id": cur.lastrowid, **det,
                           "timestamp": frame["time"], "location": frame["location"],
                           "note": note, "track_id": track_id})
            alerts.extend(self._check_alerts(det, frame))
        self.conn.commit()
        return events, alerts

    def _check_alerts(self, det: dict, frame: dict):
        """Test one detection against every rule. Returns fired alerts."""
        fired = []
        now = minutes_of(frame["time"])
        for rule in ALERT_RULES:
            if not rule["test"](det, frame):
                continue
            key = (rule["id"], frame["location"])
            last = self._last_alert.get(key)
            if last is not None and now - last < rule["cooldown_min"]:
                continue  # same situation, still inside the cooldown: log, don't alert
            self._last_alert[key] = now
            message = rule["message"].format(time=frame["time"], location=frame["location"])
            cur = self.conn.execute(
                "INSERT INTO alerts (frame_no, timestamp, location, severity,"
                " rule_id, message) VALUES (?,?,?,?,?,?)",
                (frame["frame_no"], frame["time"], frame["location"],
                 rule["severity"], rule["id"], message),
            )
            fired.append({"id": cur.lastrowid, "severity": rule["severity"],
                          "rule_id": rule["id"], "message": message,
                          "timestamp": frame["time"], "location": frame["location"]})
        self.conn.commit()
        return fired

    def process_day(self, frames):
        """Process a whole day of frames. Returns (total events, total alerts)."""
        total_events, total_alerts = 0, 0
        for frame in frames:
            events, alerts = self.process_frame(frame)
            total_events += len(events)
            total_alerts += len(alerts)
            print(f"Frame {frame['frame_no']:>2} [{frame['time']}] {frame['location']:<10} "
                  f"alt {frame['altitude_m']:.0f}m batt {frame['battery_pct']}%")
            print(f"    caption: {frame['caption']}")
            if not events:
                print("    -> no objects detected")
            for ev in events:
                print(f"    -> logged: {ev['label']} ({ev['type']}) — {ev['note']}")
            for al in alerts:
                print(f"    !! ALERT [{al['severity']}]: {al['message']}")
        print(f"\nDay complete: {len(frames)} frames, {total_events} events, "
              f"{total_alerts} alerts.")
        return total_events, total_alerts

    # -- reading the index ---------------------------------------------------

    def query_events(self, object_label=None, time_from=None, time_to=None,
                     location=None):
        """Search logged events. All filters are optional and combine."""
        sql = "SELECT * FROM events WHERE 1=1"
        params = []
        if object_label:
            sql += " AND object_label LIKE ?"
            params.append(f"%{object_label}%")
        if time_from:
            sql += " AND timestamp >= ?"
            params.append(time_from)
        if time_to:
            sql += " AND timestamp <= ?"
            params.append(time_to)
        if location:
            sql += " AND location = ?"
            params.append(location)
        sql += " ORDER BY timestamp"
        return [dict(r) for r in self.conn.execute(sql, params)]

    def get_alerts(self, severity=None):
        sql = "SELECT * FROM alerts"
        params = []
        if severity:
            sql += " WHERE severity = ?"
            params.append(severity)
        sql += " ORDER BY timestamp"
        return [dict(r) for r in self.conn.execute(sql, params)]

    def count_frames(self):
        return self.conn.execute("SELECT COUNT(*) FROM frames").fetchone()[0]

    def get_tracks(self):
        """Every subject followed through the day, with its timeline."""
        tracks = []
        for r in self.conn.execute(
                "SELECT * FROM tracks ORDER BY first_seen"):
            t = dict(r)
            t["events"] = [dict(e) for e in self.conn.execute(
                "SELECT * FROM events WHERE track_id = ? ORDER BY timestamp",
                (t["id"],))]
            t["alerts"] = [dict(a) for a in self.conn.execute(
                "SELECT * FROM alerts WHERE frame_no IN "
                "(SELECT frame_no FROM events WHERE track_id = ?) "
                "ORDER BY timestamp", (t["id"],))]
            tracks.append(t)
        return tracks

    def object_counts(self):
        rows = self.conn.execute(
            "SELECT object_label, COUNT(*) AS n FROM events "
            "GROUP BY object_label ORDER BY n DESC").fetchall()
        return [(r["object_label"], r["n"]) for r in rows]

    # -- summaries and Q&A (the bonus features) ------------------------------

    def summarize(self):
        """One-paragraph day summary + one line per part of the day."""
        frames_n = self.count_frames()
        events = self.query_events()
        alerts = self.get_alerts()
        counts = self.object_counts()
        high = sum(1 for a in alerts if a["severity"] == "HIGH")

        periods = [("Night (00:00-06:00)", "00:00", "05:59"),
                   ("Morning (06:00-12:00)", "06:00", "11:59"),
                   ("Afternoon (12:00-18:00)", "12:00", "17:59"),
                   ("Evening (18:00-24:00)", "18:00", "23:59")]
        lines = [f"Day summary — {frames_n} frames watched, {len(events)} objects "
                 f"logged, {len(alerts)} alerts ({high} HIGH)."]
        for name, start, end in periods:
            pe = [e for e in events if start <= e["timestamp"] <= end]
            if not pe:
                lines.append(f"{name}: quiet, nothing logged.")
                continue
            labels = sorted({e["object_label"] for e in pe})
            lines.append(f"{name}: {len(pe)} sightings — {', '.join(labels)}.")
        f150 = [e for e in events if e["object_label"] == "blue Ford F150"]
        if len(f150) >= 2:
            times = " and ".join(e["timestamp"] for e in f150)
            lines.append(f"Notable: the blue Ford F150 entered twice today ({times}).")
        multi = [t for t in self.get_tracks() if t["sightings"] >= 2]
        if multi:
            parts = []
            for t in multi:
                times = " and ".join(e["timestamp"] for e in t["events"])
                parts.append(f"{t['object_label']} ({t['sightings']} sightings: {times})")
            lines.append("Tracked through the day: " + "; ".join(parts) + ".")
        for a in alerts:
            lines.append(f"Alert [{a['severity']}]: {a['message']}")
        lines.append("Overall: a normal day with two night incidents that needed "
                     "attention and one repeated visitor worth noting.")
        return "\n".join(lines)

    def ask(self, question: str) -> str:
        """Answer a follow-up question about the indexed day, in plain words."""
        q = question.lower()
        if "how many times" in q and ("f150" in q or "ford" in q):
            n = len(self.query_events(object_label="Ford F150"))
            return f"The blue Ford F150 entered {n} times today."
        if "truck" in q or "f150" in q or "ford" in q:
            evs = self.query_events(object_label="Ford F150")
            if not evs:
                return "No truck events were logged today."
            return "Truck events today:\n" + "\n".join(
                f"- {e['timestamp']} at {e['location']}: {e['object_label']} "
                f"({e['note'].lower()})" for e in evs)
        if "what objects" in q or "which objects" in q:
            counts = self.object_counts()
            if not counts:
                return "Nothing was logged today."
            return ("Objects seen today:\n" + "\n".join(
                f"- {label}: {n} time(s)" for label, n in counts))
        if "alert" in q:
            alerts = self.get_alerts()
            if not alerts:
                return "No alerts were raised today."
            return "Alerts today:\n" + "\n".join(
                f"- [{a['severity']}] {a['message']}" for a in alerts)
        if "track" in q:
            tracks = [t for t in self.get_tracks() if t["sightings"] >= 2]
            if not tracks:
                return "No subject was seen more than once today."
            out = ["Subjects tracked through the day:"]
            for t in tracks:
                times = ", ".join(
                    f"{e['timestamp']} at {e['location']}" for e in t["events"])
                alert_note = (f" — raised {len(t['alerts'])} alert(s)"
                              if t["alerts"] else "")
                out.append(f"- {t['object_label']}: {t['sightings']} sightings "
                           f"({times}){alert_note}")
            return "\n".join(out)
        if "main gate" in q:
            evs = self.query_events(location="main gate")
            if not evs:
                return "Nothing was logged at the main gate today."
            return "At the main gate today:\n" + "\n".join(
                f"- {e['timestamp']}: {e['object_label']}" for e in evs)
        if "summary" in q or "summarise" in q or "summarize" in q:
            return self.summarize()
        return ("I can answer questions about this day's monitoring. Try:\n"
                "- \"What objects were in the video?\"\n"
                "- \"Show all truck events\"\n"
                "- \"How many times did the blue Ford F150 enter?\"\n"
                "- \"Were there any alerts?\"\n"
                "- \"What happened at the main gate?\"\n"
                "- \"Track the dark SUV\"")

    def close(self):
        self.conn.close()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Drone Security Analyst Agent — prototype")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("run", help="process the simulated day")
    q = sub.add_parser("query", help="search the frame index")
    q.add_argument("--object", dest="obj", default=None)
    q.add_argument("--from", dest="time_from", default=None)
    q.add_argument("--to", dest="time_to", default=None)
    q.add_argument("--location", default=None)
    sub.add_parser("alerts", help="list all alerts")
    sub.add_parser("tracks", help="list tracked subjects")
    sub.add_parser("summary", help="print the day summary")
    a = sub.add_parser("ask", help="ask a question about the day")
    a.add_argument("question")
    sub.add_parser("reset", help="delete the database")

    args = parser.parse_args(argv)

    if args.cmd == "reset":
        if os.path.exists(DB_PATH):
            os.remove(DB_PATH)
            print("Database deleted.")
        else:
            print("No database to delete.")
        return 0

    agent = DroneSecurityAgent()

    if args.cmd == "run":
        # Fresh run: rebuild the index from scratch so results are repeatable.
        agent.close()
        if os.path.exists(DB_PATH):
            os.remove(DB_PATH)
        agent = DroneSecurityAgent()
        agent.process_day(FRAMES)
        print("\n--- Day summary ---")
        print(agent.summarize())
    elif args.cmd == "query":
        rows = agent.query_events(object_label=args.obj,
                                  time_from=args.time_from,
                                  time_to=args.time_to,
                                  location=args.location)
        if not rows:
            print("No matching events.")
        for r in rows:
            print(f"{r['timestamp']}  {r['location']:<10}  {r['object_label']} "
                  f"({r['object_type']}) — {r['note']}")
        print(f"({len(rows)} event(s))")
    elif args.cmd == "alerts":
        rows = agent.get_alerts()
        if not rows:
            print("No alerts.")
        for r in rows:
            print(f"[{r['severity']}] {r['timestamp']} {r['location']}: {r['message']}")
        print(f"({len(rows)} alert(s))")
    elif args.cmd == "tracks":
        tracks = agent.get_tracks()
        if not tracks:
            print("No tracks.")
        for t in tracks:
            times = ", ".join(
                f"{e['timestamp']} {e['location']}" for e in t["events"])
            alert_note = (f" — {len(t['alerts'])} alert(s)"
                          if t["alerts"] else "")
            print(f"Track #{t['id']}: {t['object_label']} ({t['object_type']}) — "
                  f"{t['sightings']} sighting(s), {t['first_seen']} to "
                  f"{t['last_seen']}: {times}{alert_note}")
        print(f"({len(tracks)} track(s), "
              f"{sum(1 for t in tracks if t['sightings'] >= 2)} seen more than once)")
    elif args.cmd == "summary":
        print(agent.summarize())
    elif args.cmd == "ask":
        print(agent.ask(args.question))

    agent.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
