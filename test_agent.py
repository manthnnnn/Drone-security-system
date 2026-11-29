"""
test_agent.py — Tests for the Drone Security Analyst Agent.

Run:  python3 test_agent.py            (or: python3 -m unittest test_agent -v)

Each test processes the same simulated day (simulation.FRAMES) into a fresh
temporary SQLite database, so tests are independent of the main database and
of each other. Nothing here is faked: every assertion checks a value the
agent really produced.
"""

import json
import os
import tempfile
import threading
import unittest
import urllib.request

from dashboard import make_server
from drone_agent import DroneSecurityAgent, detect_objects, is_night
from simulation import FRAMES


class AgentTestBase(unittest.TestCase):
    """Process the full simulated day once per test into a throwaway DB."""

    def setUp(self):
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._tmp.close()
        self.agent = DroneSecurityAgent(db_path=self._tmp.name)
        self.agent.process_day(FRAMES)

    def tearDown(self):
        self.agent.close()
        os.remove(self._tmp.name)


class TestEventLogging(AgentTestBase):
    def test_truck_logged_correctly(self):
        """The blue Ford F150 appears twice in the day — both logged."""
        rows = self.agent.query_events(object_label="Ford F150")
        self.assertEqual(len(rows), 2)
        self.assertEqual([r["timestamp"] for r in rows], ["07:30", "12:00"])

    def test_empty_frame_produces_no_event(self):
        """Frame 3 (empty perimeter, 00:30) must log nothing."""
        rows = self.agent.query_events(time_from="00:30", time_to="00:30")
        self.assertEqual(rows, [])

    def test_all_frames_indexed(self):
        self.assertEqual(self.agent.count_frames(), 27)

    def test_total_events(self):
        self.assertEqual(len(self.agent.query_events()), 22)

    def test_second_sighting_is_noted(self):
        rows = self.agent.query_events(object_label="Ford F150")
        self.assertEqual(rows[1]["note"], "Seen again today (sighting #2)")

    def test_detector_does_not_invent_a_person(self):
        """Regression test: 'The courier motorbike is leaving' has no person."""
        dets = detect_objects("The courier motorbike is leaving the property.")
        self.assertEqual([d["type"] for d in dets], ["vehicle"])


class TestAlerts(AgentTestBase):
    def test_alert_triggered_at_midnight(self):
        """Person loitering at the main gate at 00:01 -> HIGH alert."""
        alerts = self.agent.get_alerts()
        midnight = [a for a in alerts if a["timestamp"] == "00:01"]
        self.assertEqual(len(midnight), 1)
        self.assertEqual(midnight[0]["severity"], "HIGH")
        self.assertIn("loitering at main gate", midnight[0]["message"])

    def test_loitering_cooldown_suppresses_repeat(self):
        """Same person still at the gate at 00:12 -> no second alert."""
        alerts = [a for a in self.agent.get_alerts()
                  if a["rule_id"] == "loitering_night_gate"]
        self.assertEqual(len(alerts), 1)

    def test_no_alert_for_daytime_person(self):
        """Gardener at 09:15 and children at 15:30 must not raise alerts."""
        alerts = self.agent.get_alerts()
        self.assertFalse(any(a["timestamp"] in ("09:15", "15:30") for a in alerts))

    def test_unknown_vehicle_after_hours_alerts(self):
        alerts = [a for a in self.agent.get_alerts()
                  if a["rule_id"] == "unknown_vehicle_after_hours"]
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["severity"], "MEDIUM")
        self.assertEqual(alerts[0]["timestamp"], "21:05")

    def test_same_parked_suv_does_not_realert(self):
        """SUV still parked at 23:30 -> no second unknown-vehicle alert."""
        alerts = [a for a in self.agent.get_alerts()
                  if a["rule_id"] == "unknown_vehicle_after_hours"]
        self.assertEqual(len(alerts), 1)

    def test_person_near_garage_at_night_alerts(self):
        alerts = [a for a in self.agent.get_alerts()
                  if a["rule_id"] == "person_night_garage"]
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["timestamp"], "22:10")
        self.assertEqual(alerts[0]["severity"], "HIGH")

    def test_total_alerts(self):
        self.assertEqual(len(self.agent.get_alerts()), 3)


class TestIndexQueries(AgentTestBase):
    def test_query_by_object(self):
        rows = self.agent.query_events(object_label="dark SUV")
        self.assertEqual(len(rows), 2)
        self.assertEqual([r["timestamp"] for r in rows], ["21:05", "23:30"])

    def test_query_by_time_range(self):
        rows = self.agent.query_events(time_from="00:00", time_to="06:00")
        self.assertEqual(len(rows), 3)  # person x2, dog x1

    def test_query_by_location(self):
        rows = self.agent.query_events(location="main gate")
        self.assertEqual(len(rows), 11)

    def test_query_combined_filters(self):
        rows = self.agent.query_events(object_label="person",
                                       time_from="00:00", time_to="06:00")
        self.assertEqual(len(rows), 2)

    def test_query_no_match_returns_empty(self):
        self.assertEqual(self.agent.query_events(object_label="helicopter"), [])


class TestSummaryAndQA(AgentTestBase):
    def test_summary_mentions_truck_twice(self):
        summary = self.agent.summarize()
        self.assertIn("blue Ford F150 entered twice today (07:30 and 12:00)", summary)

    def test_summary_mentions_midnight_alert(self):
        summary = self.agent.summarize()
        self.assertIn("Person loitering at main gate, 00:01.", summary)

    def test_summary_counts(self):
        summary = self.agent.summarize()
        self.assertIn("27 frames watched, 22 objects logged, 3 alerts (2 HIGH)",
                      summary)

    def test_ask_how_many_times_truck_entered(self):
        answer = self.agent.ask("How many times did the blue Ford F150 enter?")
        self.assertIn("2 times", answer)

    def test_ask_what_objects(self):
        answer = self.agent.ask("What objects were in the video?")
        self.assertIn("blue Ford F150: 2 time(s)", answer)
        self.assertIn("person: 3 time(s)", answer)

    def test_ask_alerts(self):
        answer = self.agent.ask("Were there any alerts?")
        self.assertIn("Person loitering at main gate, 00:01.", answer)
        self.assertIn("Unknown vehicle after hours", answer)

    def test_ask_unknown_question_gives_help(self):
        answer = self.agent.ask("What is the weather today?")
        self.assertIn("Try:", answer)


class TestPersistence(unittest.TestCase):
    def test_events_survive_reopen(self):
        """The index is a real database: close it, reopen it, data is there."""
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        try:
            agent = DroneSecurityAgent(db_path=tmp.name)
            agent.process_day(FRAMES)
            agent.close()
            agent2 = DroneSecurityAgent(db_path=tmp.name)
            self.assertEqual(len(agent2.query_events()), 22)
            self.assertEqual(len(agent2.get_alerts()), 3)
            agent2.close()
        finally:
            os.remove(tmp.name)


class TestDynamicInput(unittest.TestCase):
    """New frames the agent has never seen (emergency + unseen vehicle type).

    These came from manual QA: feeding the agent fresh frames to check it
    reacts correctly to dynamic input, not just to the simulated day.
    """

    def _agent_with(self, frames):
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        self._tmp = tmp.name
        agent = DroneSecurityAgent(db_path=tmp.name)
        return agent

    def tearDown(self):
        try:
            os.remove(self._tmp)
        except (AttributeError, FileNotFoundError):
            pass

    def test_emergency_intruder_at_night(self):
        agent = self._agent_with(None)
        frame = {"frame_no": 1, "time": "03:00", "location": "main gate",
                 "caption": "A person is climbing over the main gate at night.",
                 "altitude_m": 18.0, "battery_pct": 80,
                 "lat": 18.6291, "lon": 73.7998}
        _, alerts = agent.process_frame(frame)
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["severity"], "HIGH")
        self.assertIn("loitering at main gate", alerts[0]["message"])
        agent.close()

    def test_repeat_intruder_inside_cooldown_no_second_alert(self):
        agent = self._agent_with(None)
        for t in ("03:00", "03:10"):
            frame = {"frame_no": 1, "time": t, "location": "main gate",
                     "caption": "A person is near the main gate at night.",
                     "altitude_m": 18.0, "battery_pct": 80,
                     "lat": 18.6291, "lon": 73.7998}
            agent.process_frame(frame)
        alerts = [a for a in agent.get_alerts()
                  if a["rule_id"] == "loitering_night_gate"]
        self.assertEqual(len(alerts), 1)
        agent.close()

    def test_unseen_vehicle_type_is_detected(self):
        """An 'unknown white pickup truck' must be logged and alerted, not missed."""
        agent = self._agent_with(None)
        frame = {"frame_no": 1, "time": "23:30", "location": "driveway",
                 "caption": "An unknown white pickup truck is parked in the driveway.",
                 "altitude_m": 15.0, "battery_pct": 78,
                 "lat": 18.6295, "lon": 73.8002}
        events, alerts = agent.process_frame(frame)
        self.assertEqual([e["label"] for e in events], ["pickup truck (unknown)"])
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["severity"], "MEDIUM")
        agent.close()


class TestHelpers(unittest.TestCase):
    def test_is_night(self):
        self.assertTrue(is_night("00:01"))
        self.assertTrue(is_night("23:30"))
        self.assertTrue(is_night("04:59"))
        self.assertFalse(is_night("06:10"))
        self.assertFalse(is_night("12:00"))
        self.assertFalse(is_night("21:05"))  # evening, not night by our rule


class TestTracking(AgentTestBase):
    def _track(self, label, first_seen=None):
        tracks = [t for t in self.agent.get_tracks()
                  if t["object_label"] == label
                  and (first_seen is None or t["first_seen"] == first_seen)]
        self.assertEqual(len(tracks), 1, f"expected one track for {label}")
        return tracks[0]

    def test_person_at_gate_is_one_track(self):
        """00:01 + 00:12 at the gate = one loitering incident, not two people."""
        t = self._track("person", "00:01")
        self.assertEqual(t["sightings"], 2)
        self.assertEqual(t["last_seen"], "00:12")
        self.assertEqual(len(t["alerts"]), 1)
        self.assertEqual(t["alerts"][0]["severity"], "HIGH")

    def test_f150_is_one_track(self):
        """The F150 at 07:30 and 12:00 is one tracked vehicle, two sightings."""
        t = self._track("blue Ford F150")
        self.assertEqual(t["sightings"], 2)
        self.assertEqual(t["first_seen"], "07:30")
        self.assertEqual(t["last_seen"], "12:00")
        self.assertEqual(t["alerts"], [])

    def test_suv_is_one_track_with_alert(self):
        """The dark SUV at 21:05 and 23:30 is one unknown vehicle that stayed."""
        t = self._track("dark SUV (unknown)")
        self.assertEqual(t["sightings"], 2)
        self.assertEqual(len(t["alerts"]), 1)
        self.assertEqual(t["alerts"][0]["severity"], "MEDIUM")

    def test_sedan_two_visits_are_two_tracks(self):
        """Same resident car at 08:00 and 16:45: gap over 6 hours = two visits."""
        tracks = [t for t in self.agent.get_tracks()
                  if t["object_label"] == "white sedan (resident car)"]
        self.assertEqual(len(tracks), 2)
        self.assertEqual([t["first_seen"] for t in tracks], ["08:00", "16:45"])

    def test_total_tracks(self):
        tracks = self.agent.get_tracks()
        self.assertEqual(len(tracks), 17)
        multi = [t for t in tracks if t["sightings"] >= 2]
        self.assertEqual(len(multi), 5)

    def test_ask_track_lists_subjects(self):
        answer = self.agent.ask("Track the dark SUV")
        self.assertIn("dark SUV (unknown): 2 sightings", answer)
        self.assertIn("21:05 at main gate", answer)
        self.assertIn("raised 1 alert(s)", answer)


class TestDashboard(unittest.TestCase):
    """The patrol console serves the real index — same numbers as the CLI."""

    def setUp(self):
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        self._tmp = tmp.name
        self.server, self.agent = make_server(port=0, db_path=self._tmp)
        self.port = self.server.server_address[1]
        self._thread = threading.Thread(target=self.server.serve_forever,
                                        daemon=True)
        self._thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.agent.close()
        os.remove(self._tmp)

    def _get(self, path):
        with urllib.request.urlopen(
                f"http://127.0.0.1:{self.port}{path}", timeout=10) as r:
            return r.status, r.read()

    def test_homepage_serves_dashboard(self):
        status, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn(b"Live Patrol Console", body)
        self.assertIn(b"Patrol map", body)

    def test_overview_matches_cli_numbers(self):
        status, body = self._get("/api/overview")
        self.assertEqual(status, 200)
        data = json.loads(body)
        self.assertEqual(data["frames"], 27)
        self.assertEqual(data["events"], 22)
        self.assertEqual(data["alerts"], 3)
        self.assertEqual(data["high_alerts"], 2)
        self.assertIn("blue Ford F150 entered twice", data["summary"])

    def test_frames_endpoint_has_alerts_on_frame_1(self):
        status, body = self._get("/api/frames")
        data = json.loads(body)
        self.assertEqual(len(data["frames"]), 27)
        first = data["frames"][0]
        self.assertEqual(first["frame"]["timestamp"], "00:01")
        self.assertEqual(len(first["alerts"]), 1)
        self.assertEqual(first["alerts"][0]["severity"], "HIGH")

    def test_ask_endpoint_answers_from_index(self):
        status, body = self._get(
            "/api/ask?q=How%20many%20times%20did%20the%20blue%20Ford%20F150%20enter%3F")
        data = json.loads(body)
        self.assertIn("2 times", data["answer"])

    def test_events_endpoint_filters(self):
        status, body = self._get("/api/events?object=Ford%20F150")
        data = json.loads(body)
        self.assertEqual(len(data["events"]), 2)
        self.assertEqual([e["timestamp"] for e in data["events"]],
                         ["07:30", "12:00"])

    def test_tracks_endpoint(self):
        status, body = self._get("/api/tracks")
        data = json.loads(body)
        self.assertEqual(len(data["tracks"]), 17)
        suv = [t for t in data["tracks"]
               if t["object_label"] == "dark SUV (unknown)"][0]
        self.assertEqual(suv["sightings"], 2)
        self.assertEqual(len(suv["alerts"]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
