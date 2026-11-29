"""
dashboard.py — Live patrol console for the Drone Security Analyst Agent.

What this is
------------
A web dashboard on top of the agent's SQLite frame index. The CLI proves
the logic; an owner would rather *see* the day. Open http://localhost:8000
in a browser and you get:

  - a patrol map of the property with the drone moving between locations
  - a live feed panel (frame caption = the VLM output, detections, telemetry)
  - a replay of the whole simulated day, frame by frame
  - the alerts, the full events log (filterable), the day summary
  - "Ask the agent" — plain-English questions answered from the index

Everything on screen comes from the real pipeline: the server rebuilds the
day through DroneSecurityAgent on start, then serves the same SQLite rows
the CLI reads. No numbers are invented for the dashboard.

Dependencies: Python 3.10+ standard library only (http.server, sqlite3
via drone_agent). No pip installs, no network.

Usage
-----
  python3 dashboard.py              # serves on http://localhost:8000
  python3 dashboard.py --port 8080  # pick another port

Then open the URL in a browser. Stop with Ctrl-C.
"""

import argparse
import html
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from drone_agent import DroneSecurityAgent, detect_objects
from simulation import FRAMES, KNOWN_VEHICLES

HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "drone_security.db")

# Patrol-map positions (SVG viewBox 0 0 800 520) for the five locations.
LOCATIONS = {
    "main gate": (400, 48),
    "driveway": (400, 190),
    "garage": (590, 190),
    "garden": (215, 340),
    "perimeter": (120, 430),
}


# ---------------------------------------------------------------------------
# Data layer: rebuild the day, then serve the index
# ---------------------------------------------------------------------------

def build_agent(db_path: str = DB_PATH) -> DroneSecurityAgent:
    """Fresh rebuild of the simulated day (repeatable, like `run`)."""
    if os.path.exists(db_path):
        os.remove(db_path)
    agent = DroneSecurityAgent(db_path=db_path)
    for frame in FRAMES:
        agent.process_frame(frame)
    return agent


def frame_view(agent: DroneSecurityAgent):
    """All 27 frames, each with its events and alerts, for the replay."""
    out = []
    rows = agent.conn.execute(
        "SELECT * FROM frames ORDER BY frame_no").fetchall()
    for r in rows:
        f = dict(r)
        events = [dict(e) for e in agent.conn.execute(
            "SELECT * FROM events WHERE frame_no = ? ORDER BY id",
            (f["frame_no"],))]
        alerts = [dict(a) for a in agent.conn.execute(
            "SELECT * FROM alerts WHERE frame_no = ? ORDER BY id",
            (f["frame_no"],))]
        out.append({"frame": f, "events": events, "alerts": alerts})
    return out


def overview(agent: DroneSecurityAgent):
    """The numbers and text the dashboard header and summary show."""
    frames_n = agent.count_frames()
    events = agent.query_events()
    alerts = agent.get_alerts()
    high = sum(1 for a in alerts if a["severity"] == "HIGH")
    tracks = agent.get_tracks()
    return {
        "frames": frames_n,
        "events": len(events),
        "alerts": len(alerts),
        "high_alerts": high,
        "locations": len(LOCATIONS),
        "tracks": len(tracks),
        "multi_tracks": [t for t in tracks if t["sightings"] >= 2],
        "object_counts": [{"label": label, "n": n}
                          for label, n in agent.object_counts()],
        "alerts_list": alerts,
        "summary": agent.summarize(),
        "known_vehicles": sorted(KNOWN_VEHICLES),
    }


# ---------------------------------------------------------------------------
# Dashboard page (single self-contained HTML file, served inline)
# ---------------------------------------------------------------------------

DASHBOARD_HTML = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FlytBase &mdash; Drone Security Analyst</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>
/* ================================================================
   FLYTBASE DESIGN TOKENS
   Brand: Signal Orange #D95B28 / #EC7D42
   Bg:    tricolor gradient — periwinkle → lavender → peach-orange
   ================================================================ */
:root {
  /* FlytBase Signal Orange — the ONE brand accent */
  --brand:        #D95B28;
  --brand-dark:   #B84B1E;
  --brand-light:  #EC7D42;
  --brand-xlight: #F7A07A;
  --brand-soft:   #FDF0E8;
  --brand-mid:    #F9C5A1;
  --grad-brand:   linear-gradient(135deg, #EC7D42 0%, #D95B28 100%);
  --grad-brand-v: linear-gradient(180deg, #EC7D42 0%, #D95B28 100%);

  /* Page background — rich tricolor gradient, clearly visible */
  --bg-start:   #D6E0F0;   /* cool periwinkle-steel */
  --bg-mid:     #E0D8F0;   /* soft lavender */
  --bg-end:     #F0DDD2;   /* warm peach-orange (FlytBase tint) */
  --bg-gradient: linear-gradient(140deg, #D6E0F0 0%, #DFD8F2 38%, #EDDED2 72%, #F0DDD2 100%);

  /* Surfaces — frosted glass over the coloured bg */
  --surface:        rgba(255,255,255,0.86);
  --surface-raised: rgba(255,255,255,0.96);
  --surface-inset:  rgba(249,250,253,0.82);
  --glass-border:   rgba(255,255,255,0.65);

  /* Borders */
  --border:         rgba(90,80,100,0.12);
  --border-strong:  rgba(90,80,100,0.22);

  /* Text */
  --text:   #1A1A1A;   /* FlytBase charcoal */
  --text2:  #2E2E2E;
  --muted:  #5A5870;
  --dim:    #8A8A9A;

  /* FlytBase exact status colors */
  --red:        #F43F5E;
  --red-soft:   rgba(244,63,94,0.08);
  --red-mid:    rgba(244,63,94,0.20);
  --red-grad:   linear-gradient(135deg,#FB7185 0%,#F43F5E 100%);

  --amber:      #D9A441;
  --amber-soft: rgba(217,164,65,0.10);
  --amber-mid:  rgba(217,164,65,0.28);
  --amber-grad: linear-gradient(135deg,#FCD34D 0%,#D9A441 100%);

  --green:      #3A7A65;
  --green-soft: rgba(58,122,101,0.08);
  --green-mid:  rgba(58,122,101,0.22);
  --green-grad: linear-gradient(135deg,#34D399 0%,#3A7A65 100%);

  --info:       #3E6F9E;
  --info-soft:  rgba(62,111,158,0.08);
  --info-mid:   rgba(62,111,158,0.20);
  --info-grad:  linear-gradient(135deg,#60A5FA 0%,#3E6F9E 100%);

  --purple:     #7C4FA0;
  --purple-soft:rgba(124,79,160,0.08);
  --purple-mid: rgba(124,79,160,0.20);

  /* Shadows — warmer, matched to bg */
  --shadow-xs:  0 1px 3px rgba(60,30,10,.06), 0 1px 2px rgba(60,30,10,.04);
  --shadow-sm:  0 2px 10px rgba(60,30,10,.09), 0 1px 4px rgba(60,30,10,.06);
  --shadow:     0 4px 24px rgba(60,30,10,.11), 0 2px 8px rgba(60,30,10,.07);
  --shadow-md:  0 8px 36px rgba(60,30,10,.13), 0 2px 10px rgba(60,30,10,.08);
  --shadow-brand: 0 4px 18px rgba(217,91,40,.35);

  /* Shape */
  --r-sm: 10px; --r: 16px; --r-lg: 22px; --r-xl: 28px;
}

*,*::before,*::after { box-sizing:border-box; margin:0; padding:0 }
html { scroll-behavior:smooth }
body {
  background: var(--bg-start);
  background: var(--bg-gradient);
  background-attachment: fixed;
  color: var(--text);
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  font-size: 13.5px; line-height: 1.55;
  -webkit-font-smoothing: antialiased;
  min-height: 100vh;
}
.wrap { max-width:1380px; margin:0 auto; padding:20px 24px 64px }

/* ── HEADER ── */
header {
  display:flex; align-items:center; gap:18px;
  padding:12px 24px; min-height:70px;
  background: var(--surface-raised);
  border:1px solid var(--glass-border);
  border-radius: var(--r-xl);
  box-shadow: var(--shadow-sm), inset 0 1px 0 rgba(255,255,255,0.8);
  margin-bottom: 20px;
  flex-wrap: wrap;
  position: relative; overflow: hidden;
  backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
}
/* FlytBase orange brand stripe */
header::before {
  content:''; position:absolute; inset:0 0 auto 0;
  height:3px; background:var(--grad-brand);
  border-radius:var(--r-xl) var(--r-xl) 0 0;
}

/* FlytBase logo lockup */
.flytbase-logo {
  display:flex; align-items:center; gap:10px; flex-shrink:0;
}
.fb-mark {
  width:40px; height:40px; border-radius:11px;
  background: var(--grad-brand);
  display:flex; align-items:center; justify-content:center;
  box-shadow: var(--shadow-brand);
  flex-shrink:0;
}
.fb-mark svg { width:24px; height:24px; }

.fb-wordmark {
  display:flex; flex-direction:column; gap:1px;
}
.fb-name {
  font-size:17px; font-weight:800; letter-spacing:-.5px;
  color: var(--text); line-height:1;
}
.fb-name span {
  background: var(--grad-brand);
  -webkit-background-clip:text; -webkit-text-fill-color:transparent;
  background-clip:text;
}
.fb-product {
  font-size:10.5px; font-weight:500; letter-spacing:.2px;
  color: var(--muted);
}

.header-divider {
  width:1px; height:28px;
  background:var(--border-strong); margin:0 4px; flex-shrink:0;
}

.header-sub-info {
  font-size:12px; color:var(--muted); font-weight:400;
}
.header-sub-info strong { color:var(--text2); font-weight:600; }

.spacer { flex:1; min-width:0 }

/* telemetry pills */
.tele-bar { display:flex; gap:6px; flex-wrap:nowrap; }
.tele-pill {
  display:inline-flex; align-items:center; gap:7px;
  background:rgba(255,255,255,0.7);
  border:1px solid var(--glass-border);
  border-radius:999px; padding:5px 13px;
  font-size:12px; font-weight:500; color:var(--muted); white-space:nowrap;
  backdrop-filter:blur(8px);
}
.tele-pill b { color:var(--text2); font-weight:650; }
.dot-sm { width:6px; height:6px; border-radius:50%; background:var(--brand); flex-shrink:0; }

/* badges */
.badge {
  display:inline-flex; align-items:center; gap:7px;
  font-size:11.5px; font-weight:600; padding:5px 13px;
  border-radius:999px; white-space:nowrap;
  backdrop-filter:blur(8px);
}
.live-dot {
  width:7px; height:7px; border-radius:50%;
  background:var(--green); flex-shrink:0;
  animation:livePulse 2s ease-in-out infinite;
}
@keyframes livePulse {
  0%,100%{opacity:1;box-shadow:0 0 0 0 rgba(58,122,101,.5)}
  50%{opacity:.8;box-shadow:0 0 0 5px rgba(58,122,101,0)}
}
.badge.live {
  background:rgba(58,122,101,0.10);
  color:var(--green); border:1px solid var(--green-mid);
}
.badge.sim {
  background:rgba(255,255,255,0.65);
  color:var(--muted); border:1px solid var(--border);
}

/* ── STAT CARDS ── */
.stats {
  display:grid; grid-template-columns:repeat(5,1fr);
  gap:14px; margin-bottom:20px;
}
.stat {
  background:var(--surface);
  border:1px solid var(--glass-border);
  border-radius:var(--r); padding:20px 20px 18px;
  box-shadow:var(--shadow-xs), inset 0 1px 0 rgba(255,255,255,.75);
  position:relative; overflow:hidden;
  transition:transform .18s cubic-bezier(.4,0,.2,1), box-shadow .18s;
  backdrop-filter:blur(12px); -webkit-backdrop-filter:blur(12px);
}
.stat:hover { transform:translateY(-3px); box-shadow:var(--shadow); }

.stat-bar {
  position:absolute; top:0; left:0; right:0;
  height:3px; border-radius:var(--r) var(--r) 0 0;
}
.stat-bar.brand  { background:var(--grad-brand); }
.stat-bar.green  { background:var(--green-grad); }
.stat-bar.red    { background:var(--red-grad); }
.stat-bar.amber  { background:var(--amber-grad); }
.stat-bar.info   { background:var(--info-grad); }

.stat-label { font-size:10.5px; font-weight:600; text-transform:uppercase; letter-spacing:.7px; color:var(--dim); margin-bottom:8px; }
.stat-num { font-size:36px; font-weight:800; line-height:1; letter-spacing:-1.5px; color:var(--text); }
.stat-num.brand { color:var(--brand); }
.stat-num.green { color:var(--green); }
.stat-num.red   { color:var(--red);   }
.stat-num.amber { color:var(--amber); }
.stat-num.info  { color:var(--info);  }

.stat-glow { position:absolute; bottom:-20px; right:-10px; width:80px; height:80px; border-radius:50%; opacity:.10; }
.stat-glow.brand { background:var(--brand); }
.stat-glow.green { background:var(--green); }
.stat-glow.red   { background:var(--red);   }
.stat-glow.amber { background:var(--amber); }
.stat-glow.info  { background:var(--info);  }

/* ── LAYOUT ── */
.grid { display:grid; grid-template-columns:1.55fr 1fr; gap:16px; align-items:start; }

/* ── PANEL ── */
.panel {
  background:var(--surface);
  border:1px solid var(--glass-border);
  border-radius:var(--r); padding:20px 22px;
  box-shadow:var(--shadow-xs), inset 0 1px 0 rgba(255,255,255,.70);
  margin-bottom:16px;
  backdrop-filter:blur(12px); -webkit-backdrop-filter:blur(12px);
}
.panel-header { display:flex; align-items:center; gap:10px; margin-bottom:18px; }
.section-mark { width:4px; height:20px; border-radius:999px; flex-shrink:0; }
.section-mark.brand  { background:var(--grad-brand); }
.section-mark.red    { background:var(--red-grad);   }
.section-mark.green  { background:var(--green-grad); }
.section-mark.amber  { background:var(--amber-grad); }
.section-mark.purple { background:linear-gradient(135deg,#A855F7,var(--purple)); }
.section-mark.info   { background:var(--info-grad);  }
.panel-title { font-size:13.5px; font-weight:700; letter-spacing:-.2px; color:var(--text); flex:1; }

.chip-count {
  display:inline-flex; align-items:center;
  font-size:11px; font-weight:600; padding:3px 10px;
  border-radius:999px; white-space:nowrap;
}
.chip-count.brand  { background:var(--brand-soft); color:var(--brand); border:1px solid var(--brand-mid); }
.chip-count.red    { background:var(--red-soft);   color:var(--red);   border:1px solid var(--red-mid); }
.chip-count.amber  { background:var(--amber-soft); color:var(--amber); border:1px solid var(--amber-mid); }
.chip-count.info   { background:var(--info-soft);  color:var(--info);  border:1px solid var(--info-mid); }
.chip-count.green  { background:var(--green-soft); color:var(--green); border:1px solid var(--green-mid); }
.chip-count.muted  { background:rgba(255,255,255,0.7); color:var(--muted); border:1px solid var(--border); }

/* ── MAP ── */
#map { width:100%; height:auto; display:block; border-radius:14px; border:1px solid var(--glass-border); }
#drone { transition:transform 1.1s cubic-bezier(.4,0,.2,1); }

/* ── CONTROLS ── */
.controls { display:flex; align-items:center; gap:8px; margin-top:16px; flex-wrap:wrap; }
.btn {
  display:inline-flex; align-items:center; gap:5px;
  padding:8px 18px; border:none; border-radius:var(--r-sm);
  font-family:inherit; font-size:13px; font-weight:600; cursor:pointer;
  transition:transform .12s, box-shadow .15s, opacity .15s;
  letter-spacing:-.1px; white-space:nowrap;
}
.btn-primary {
  background:var(--grad-brand); color:#fff;
  box-shadow:0 2px 10px rgba(217,91,40,.35);
}
.btn-primary:hover { transform:translateY(-1px); box-shadow:0 4px 20px rgba(217,91,40,.48); }
.btn-primary:active { transform:translateY(0); opacity:.9; }
.btn-ghost {
  background:rgba(255,255,255,0.75); color:var(--text2);
  border:1px solid var(--border); box-shadow:var(--shadow-xs);
  backdrop-filter:blur(8px);
}
.btn-ghost:hover { background:rgba(255,255,255,0.95); border-color:var(--border-strong); }

input[type=range] {
  flex:1; min-width:80px; -webkit-appearance:none; appearance:none;
  height:4px; border-radius:999px; outline:none; cursor:pointer; border:none;
  background:linear-gradient(to right,var(--brand) 0%,var(--brand) var(--pct,0%),rgba(90,80,100,.22) var(--pct,0%),rgba(90,80,100,.22) 100%);
}
input[type=range]::-webkit-slider-thumb {
  -webkit-appearance:none; width:16px; height:16px; border-radius:50%;
  background:#fff; border:2.5px solid var(--brand);
  box-shadow:0 1px 6px rgba(217,91,40,.40); cursor:pointer; transition:transform .12s;
}
input[type=range]::-webkit-slider-thumb:hover { transform:scale(1.2); }
select {
  background:rgba(255,255,255,0.75); color:var(--text2);
  border:1px solid var(--border); border-radius:var(--r-sm);
  padding:7px 11px; font-size:12.5px; font-family:inherit; font-weight:500;
  cursor:pointer; outline:none; backdrop-filter:blur(8px);
}
select:focus { border-color:var(--brand); box-shadow:0 0 0 3px rgba(217,91,40,.12); }
.frame-label { font-size:12px; color:var(--muted); white-space:nowrap; font-weight:500; }

/* ── LIVE FEED ── */
.feed-top { display:flex; align-items:baseline; gap:10px; margin-bottom:14px; }
.feed-time { font-size:28px; font-weight:800; letter-spacing:-1.5px; color:var(--text); }
.feed-divider { color:var(--dim); font-size:20px; font-weight:300; }
.feed-loc {
  font-size:15px; font-weight:600;
  background:var(--grad-brand); -webkit-background-clip:text;
  -webkit-text-fill-color:transparent; background-clip:text;
}

.caption-block {
  position:relative;
  background:linear-gradient(135deg,rgba(253,240,232,.8) 0%,rgba(249,250,253,.9) 100%);
  border:1px solid var(--brand-mid); border-radius:13px;
  padding:14px 16px 14px 20px; margin-bottom:14px;
}
.caption-block::before {
  content:''; position:absolute; left:0; top:10px; bottom:10px;
  width:3px; background:var(--grad-brand); border-radius:0 2px 2px 0;
}
.caption-tag { font-size:10px; font-weight:700; letter-spacing:1px; text-transform:uppercase; color:var(--brand); margin-bottom:6px; }
.caption-text { font-size:14px; color:var(--text2); line-height:1.65; }

.chips { display:flex; flex-wrap:wrap; gap:7px; margin-bottom:16px; }
.chip {
  display:inline-flex; align-items:center; gap:5px;
  padding:5px 12px; border-radius:999px;
  font-size:12px; font-weight:500; transition:transform .12s;
}
.chip::before { content:''; width:6px; height:6px; border-radius:50%; flex-shrink:0; }
.chip:hover { transform:translateY(-1px); }
.chip.person  { background:var(--purple-soft); border:1px solid var(--purple-mid); color:var(--purple); }
.chip.person::before  { background:var(--purple); }
.chip.vehicle { background:var(--brand-soft); border:1px solid var(--brand-mid); color:var(--brand-dark); }
.chip.vehicle::before { background:var(--brand); }
.chip.animal  { background:var(--green-soft); border:1px solid var(--green-mid); color:var(--green); }
.chip.animal::before  { background:var(--green); }
.chip.none    { background:rgba(255,255,255,0.7); border:1px solid var(--border); color:var(--dim); font-style:italic; }
.chip.none::before { background:var(--dim); }

.tele-grid { display:grid; grid-template-columns:repeat(4,1fr); gap:10px; }
.tele-cell {
  background:rgba(255,255,255,0.65);
  border:1px solid var(--glass-border); border-radius:13px;
  padding:12px 14px; text-align:center; backdrop-filter:blur(8px);
}
.tele-key { font-size:10px; font-weight:700; text-transform:uppercase; letter-spacing:.8px; color:var(--dim); margin-bottom:5px; }
.tele-val { font-size:17px; font-weight:700; color:var(--text); letter-spacing:-.5px; }

/* ── ALERTS ── */
.alert-card {
  display:flex; gap:12px; align-items:flex-start;
  border-radius:13px; padding:14px 16px;
  margin-bottom:10px; cursor:pointer;
  border:1px solid transparent;
  transition:transform .15s, box-shadow .15s, border-color .15s;
}
.alert-card:last-child { margin-bottom:0; }
.alert-card:hover { transform:translateX(3px); box-shadow:var(--shadow-sm); }
.alert-card.HIGH   { background:rgba(244,63,94,0.07);  border-color:var(--red-mid); }
.alert-card.MEDIUM { background:rgba(217,164,65,0.08); border-color:var(--amber-mid); }

.alert-indicator { width:36px; height:36px; flex-shrink:0; border-radius:10px; display:flex; align-items:center; justify-content:center; }
.alert-card.HIGH   .alert-indicator { background:var(--red-mid); }
.alert-card.MEDIUM .alert-indicator { background:var(--amber-mid); }
.sev-icon { width:14px; height:14px; border-radius:2px; transform:rotate(45deg); }
.alert-card.HIGH   .sev-icon { background:var(--red);   }
.alert-card.MEDIUM .sev-icon { background:var(--amber); }
.sev-label {
  display:inline-block; font-size:10px; font-weight:700;
  letter-spacing:.9px; padding:2px 8px; border-radius:6px; margin-bottom:5px;
}
.alert-card.HIGH   .sev-label { background:var(--red-mid);   color:#9B1C2E; }
.alert-card.MEDIUM .sev-label { background:var(--amber-mid); color:#92510A; }
.alert-msg  { font-weight:650; font-size:13.5px; color:var(--text); }
.alert-meta { color:var(--muted); font-size:12px; margin-top:2px; line-height:1.4; }
code.rule-id { font-size:11px; font-family:'SF Mono','Fira Mono',monospace; background:rgba(0,0,0,.06); color:var(--muted); padding:1px 6px; border-radius:5px; }
.alert-card.flash { border-color:var(--red) !important; box-shadow:0 0 0 3px rgba(244,63,94,.15); }
.info-note { font-size:12px; color:var(--muted); background:rgba(255,255,255,0.65); border:1px solid var(--border); border-radius:var(--r-sm); padding:10px 14px; margin-top:12px; line-height:1.65; }

/* ── TRACKS ── */
.track-card {
  border:1px solid var(--border); border-radius:13px;
  padding:14px 16px; margin-bottom:10px; cursor:pointer;
  background:rgba(255,255,255,0.55);
  transition:transform .15s, box-shadow .15s, border-color .15s;
  backdrop-filter:blur(6px);
}
.track-card:last-child { margin-bottom:0; }
.track-card:hover { border-color:var(--brand); transform:translateX(3px); box-shadow:var(--shadow-sm); }
.track-top { display:flex; align-items:center; gap:8px; }
.track-name { flex:1; font-weight:650; font-size:13.5px; color:var(--text); min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.type-pill { font-size:10.5px; font-weight:700; padding:2px 9px; border-radius:999px; letter-spacing:.2px; flex-shrink:0; }
.type-pill.person  { background:var(--purple-soft); color:var(--purple); border:1px solid var(--purple-mid); }
.type-pill.vehicle { background:var(--brand-soft);  color:var(--brand-dark); border:1px solid var(--brand-mid); }
.type-pill.animal  { background:var(--green-soft);  color:var(--green); border:1px solid var(--green-mid); }
.sighting-pill { font-size:11px; font-weight:700; padding:2px 9px; border-radius:999px; background:var(--grad-brand); color:#fff; box-shadow:0 1px 6px rgba(217,91,40,.35); flex-shrink:0; }
.track-span { font-size:11.5px; color:var(--muted); margin-top:4px; font-weight:500; }
.track-timeline { margin-top:7px; background:rgba(255,255,255,0.65); border:1px solid var(--border); border-radius:9px; padding:8px 12px; font-size:12px; color:var(--muted); line-height:1.7; }
.track-timeline b { color:var(--text2); }
.track-alert-tag { display:inline-flex; align-items:center; gap:5px; margin-top:8px; font-size:11px; font-weight:700; background:var(--red-mid); color:#9B1C2E; border-radius:7px; padding:3px 10px; }
.track-alert-tag::before { content:''; width:6px; height:6px; border-radius:50%; background:var(--red); }

/* ── EVENTS TABLE ── */
.filters { display:flex; gap:8px; margin-bottom:14px; }
.filter-input, .filter-select {
  background:rgba(255,255,255,0.75); color:var(--text);
  border:1px solid var(--border); border-radius:var(--r-sm);
  padding:9px 13px; font-size:13px; font-family:inherit; outline:none;
  transition:border-color .15s, box-shadow .15s;
  backdrop-filter:blur(8px);
}
.filter-input { flex:1; }
.filter-select { flex:0 0 155px; cursor:pointer; font-weight:500; }
.filter-input:focus, .filter-select:focus { border-color:var(--brand); box-shadow:0 0 0 3px rgba(217,91,40,.12); }
.filter-input::placeholder { color:var(--dim); }

.table-wrap { border-radius:13px; border:1px solid var(--glass-border); overflow:hidden; }
table { width:100%; border-collapse:collapse; font-size:13px; }
thead { background:rgba(255,255,255,0.65); backdrop-filter:blur(8px); }
th { text-align:left; color:var(--dim); font-size:10.5px; font-weight:700; text-transform:uppercase; letter-spacing:.7px; padding:10px 13px; border-bottom:1px solid var(--border); }
td { padding:10px 13px; border-bottom:1px solid var(--border); color:var(--text2); background:rgba(255,255,255,0.45); }
tbody tr:last-child td { border-bottom:none; }
tbody tr { cursor:pointer; transition:background .1s; }
tbody tr:hover td { background:var(--brand-soft); }
tbody tr.current td { background:rgba(217,91,40,.06); }
.time-cell { font-weight:650; color:var(--text); font-variant-numeric:tabular-nums; }
.empty-msg { text-align:center; color:var(--dim); padding:28px 0; font-size:13px; background:rgba(255,255,255,0.45); }

/* ── ASK BOX ── */
.ask-row { display:flex; gap:8px; }
.ask-input {
  flex:1; background:rgba(255,255,255,0.80); color:var(--text);
  border:1.5px solid var(--border); border-radius:var(--r-sm);
  padding:11px 15px; font-size:13.5px; font-family:inherit; outline:none;
  transition:border-color .15s, box-shadow .15s;
  backdrop-filter:blur(8px);
}
.ask-input:focus { border-color:var(--brand); box-shadow:0 0 0 3px rgba(217,91,40,.13); }
.ask-input::placeholder { color:var(--dim); }
.suggest { display:flex; flex-wrap:wrap; gap:7px; margin-top:12px; }
.suggest-btn {
  background:rgba(255,255,255,0.75); color:var(--muted);
  border:1px solid var(--border); border-radius:999px;
  padding:5px 13px; font-size:12px; font-family:inherit; font-weight:500; cursor:pointer;
  transition:all .15s; backdrop-filter:blur(8px);
}
.suggest-btn:hover { background:var(--brand-soft); color:var(--brand-dark); border-color:var(--brand-mid); }
#answer {
  display:none; margin-top:13px;
  background:linear-gradient(135deg,rgba(58,122,101,.07) 0%,rgba(255,255,255,.8) 100%);
  border:1px solid var(--green-mid); border-radius:13px;
  padding:14px 16px; font-size:13.5px; color:var(--text2); line-height:1.65;
}
#answer-text { white-space:pre-wrap; display:block; }
.answer-label { display:block; font-size:10px; font-weight:700; letter-spacing:1px; text-transform:uppercase; color:var(--green); margin-bottom:8px; }

/* ── SUMMARY ── */
.summary-card { background:rgba(255,255,255,0.65); border:1px solid var(--border); border-radius:13px; padding:15px 17px; font-size:13.5px; color:var(--text2); line-height:1.8; white-space:pre-wrap; }

/* ── OBJ BARS ── */
.obj-row { display:flex; align-items:center; gap:10px; padding:9px 2px; border-bottom:1px solid var(--border); }
.obj-row:last-child { border-bottom:none; }
.obj-name { flex:0 0 160px; font-size:13px; color:var(--text2); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; font-weight:500; }
.bar-track { flex:1; height:5px; background:rgba(90,80,100,.12); border-radius:999px; overflow:hidden; }
.bar-fill { height:100%; background:var(--grad-brand); border-radius:999px; transition:width .5s cubic-bezier(.4,0,.2,1); }
.obj-count { flex:0 0 32px; text-align:right; font-size:13px; font-weight:700; color:var(--text); }

/* ── FOOTER ── */
footer {
  margin-top:10px; border-top:1px solid var(--border);
  padding:24px 0 4px; text-align:center;
  color:var(--dim); font-size:12px; line-height:1.9;
}
footer b { color:var(--muted); font-weight:600; }
.fb-footer-logo {
  display:inline-flex; align-items:center; gap:7px;
  font-size:13px; font-weight:700; color:var(--brand);
  margin-bottom:6px;
}
.fb-footer-mark {
  width:20px; height:20px; border-radius:5px;
  background:var(--grad-brand); display:inline-flex; align-items:center; justify-content:center;
}
.fb-footer-mark svg { width:12px; height:12px; }

/* ── RESPONSIVE ── */
@media(max-width:1100px){.grid{grid-template-columns:1fr}.stats{grid-template-columns:repeat(3,1fr)}.tele-bar{display:none}}
@media(max-width:600px){.stats{grid-template-columns:repeat(2,1fr)}.wrap{padding:12px 14px 48px}header{padding:0 16px}.tele-grid{grid-template-columns:repeat(2,1fr)}.obj-name{flex:0 0 110px}}
</style>
</head>
<body>
<div class="wrap">

<!-- HEADER -->
<header>
  <div class="flytbase-logo">
    <div class="fb-mark">
      <!-- FlytBase-style drone mark SVG -->
      <svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="12" r="2.8" fill="#fff" stroke="none"/>
        <line x1="12" y1="9.2" x2="12" y2="4"/>
        <line x1="12" y1="14.8" x2="12" y2="20"/>
        <line x1="9.2" y1="12" x2="4" y2="12"/>
        <line x1="14.8" y1="12" x2="20" y2="12"/>
        <circle cx="12" cy="4"  r="1.8" fill="#fff" stroke="none"/>
        <circle cx="12" cy="20" r="1.8" fill="#fff" stroke="none"/>
        <circle cx="4"  cy="12" r="1.8" fill="#fff" stroke="none"/>
        <circle cx="20" cy="12" r="1.8" fill="#fff" stroke="none"/>
      </svg>
    </div>
    <div class="fb-wordmark">
      <div class="fb-name">Flyt<span>Base</span></div>
      <div class="fb-product">Drone Security Analyst</div>
    </div>
  </div>

  <div class="header-divider"></div>
  <div class="header-sub-info">
    <strong>Live Patrol Console</strong> &mdash; 1 property &middot; 1 simulated day
  </div>

  <div class="spacer"></div>

  <div class="tele-bar" id="tele-head">
    <div class="tele-pill"><div class="dot-sm"></div>ALT <b>&nbsp;&mdash;</b></div>
    <div class="tele-pill"><div class="dot-sm"></div>BATT <b>&nbsp;&mdash;</b></div>
    <div class="tele-pill"><div class="dot-sm"></div>GPS <b>&nbsp;&mdash;</b></div>
  </div>
  <span class="badge live"><span class="live-dot"></span>Live Patrol</span>
  <span class="badge sim">Perception Simulated</span>
</header>

<!-- STAT CARDS -->
<div class="stats">
  <div class="stat"><div class="stat-bar brand"></div><div class="stat-glow brand"></div><div class="stat-label">Frames Watched</div><div class="stat-num brand" id="st-frames">&mdash;</div></div>
  <div class="stat"><div class="stat-bar green"></div><div class="stat-glow green"></div><div class="stat-label">Objects Logged</div><div class="stat-num green" id="st-events">&mdash;</div></div>
  <div class="stat"><div class="stat-bar red"></div><div class="stat-glow red"></div><div class="stat-label">Alerts Raised</div><div class="stat-num red" id="st-alerts">&mdash;</div></div>
  <div class="stat"><div class="stat-bar red"></div><div class="stat-glow red"></div><div class="stat-label">HIGH Severity</div><div class="stat-num red" id="st-high">&mdash;</div></div>
  <div class="stat"><div class="stat-bar info"></div><div class="stat-glow info"></div><div class="stat-label">Patrol Zones</div><div class="stat-num info" id="st-locs">&mdash;</div></div>
</div>

<!-- GRID -->
<div class="grid">

  <!-- LEFT -->
  <div>
    <!-- Patrol Map -->
    <div class="panel">
      <div class="panel-header">
        <div class="section-mark brand"></div>
        <div class="panel-title" style="text-transform:capitalize">Patrol map</div>
        <span class="chip-count muted" id="map-status">&mdash;</span>
      </div>
      <svg id="map" viewBox="0 0 800 520" role="img" aria-label="Property patrol map">
        <defs>
          <linearGradient id="bgG" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%"   stop-color="#EDE8F5"/>
            <stop offset="50%"  stop-color="#F5EDE8"/>
            <stop offset="100%" stop-color="#FDF0E8"/>
          </linearGradient>
          <linearGradient id="brandG" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="#EC7D42"/>
            <stop offset="100%" stop-color="#D95B28"/>
          </linearGradient>
          <linearGradient id="houseG" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%"   stop-color="rgba(255,255,255,0.95)"/>
            <stop offset="100%" stop-color="rgba(253,240,232,0.90)"/>
          </linearGradient>
          <filter id="droneGlow" x="-60%" y="-60%" width="220%" height="220%">
            <feGaussianBlur in="SourceGraphic" stdDeviation="5" result="blur"/>
            <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
          </filter>
        </defs>

        <!-- Map bg -->
        <rect x="0" y="0" width="800" height="520" rx="13" fill="url(#bgG)"/>

        <!-- Perimeter -->
        <rect x="40" y="20" width="720" height="480" rx="12" fill="none" stroke="#E0C8B8" stroke-width="1.5" stroke-dasharray="10 7"/>
        <text x="62" y="43" fill="#C0A898" font-size="10" font-family="Inter,sans-serif" font-weight="600" letter-spacing="1.2">PERIMETER FENCE</text>

        <!-- Paths -->
        <path d="M400 58 L400 190 L590 190" fill="none" stroke="#E0C8B8" stroke-width="2" stroke-dasharray="6 8"/>
        <path d="M400 190 L215 340"          fill="none" stroke="#E0C8B8" stroke-width="2" stroke-dasharray="6 8"/>
        <path d="M400 190 L120 430"          fill="none" stroke="#E0C8B8" stroke-width="2" stroke-dasharray="6 8"/>

        <!-- House -->
        <rect x="522" y="88" width="144" height="68" rx="12" fill="url(#houseG)" stroke="#E0C8B8" stroke-width="1.5"/>
        <rect x="522" y="88" width="144" height="28" rx="10" fill="rgba(217,91,40,.08)"/>
        <rect x="522" y="106" width="144" height="10"      fill="rgba(217,91,40,.08)"/>
        <text x="594" y="107" text-anchor="middle" fill="#D95B28" font-size="11" font-family="Inter,sans-serif" font-weight="700">RESIDENCE</text>
        <text x="594" y="135" text-anchor="middle" fill="#B59E90" font-size="10" font-family="Inter,sans-serif">Private Property</text>
        <text x="594" y="149" text-anchor="middle" fill="#D0B8A8" font-size="9"  font-family="Inter,sans-serif">Monitored Zone</text>

        <!-- Courtyard -->
        <rect x="332" y="248" width="128" height="64" rx="10" fill="url(#houseG)" stroke="#E0C8B8" stroke-width="1.5"/>
        <text x="396" y="284" text-anchor="middle" fill="#C0A898" font-size="11" font-family="Inter,sans-serif" font-weight="600">COURTYARD</text>

        <!-- Location nodes -->
        <g id="loc-main-gate"><circle cx="400" cy="58" r="10" fill="white" stroke="#E0C8B8" stroke-width="1.5"/><circle cx="400" cy="58" r="5" fill="url(#brandG)"/><text x="426" y="62" text-anchor="start" fill="#D95B28" font-size="11" font-family="Inter,sans-serif" font-weight="700" letter-spacing=".3">MAIN GATE</text></g>
        <g id="loc-driveway"><circle cx="400" cy="190" r="10" fill="white" stroke="#E0C8B8" stroke-width="1.5"/><circle cx="400" cy="190" r="5" fill="url(#brandG)"/><text x="338" y="215" text-anchor="middle" fill="#D95B28" font-size="11" font-family="Inter,sans-serif" font-weight="700" letter-spacing=".3">DRIVEWAY</text></g>
        <g id="loc-garage"><circle cx="590" cy="190" r="10" fill="white" stroke="#E0C8B8" stroke-width="1.5"/><circle cx="590" cy="190" r="5" fill="url(#brandG)"/><text x="590" y="220" text-anchor="middle" fill="#D95B28" font-size="11" font-family="Inter,sans-serif" font-weight="700" letter-spacing=".3">GARAGE</text></g>
        <g id="loc-garden"><circle cx="215" cy="340" r="10" fill="white" stroke="#E0C8B8" stroke-width="1.5"/><circle cx="215" cy="340" r="5" fill="url(#brandG)"/><text x="215" y="368" text-anchor="middle" fill="#D95B28" font-size="11" font-family="Inter,sans-serif" font-weight="700" letter-spacing=".3">GARDEN</text></g>
        <g id="loc-perimeter"><circle cx="120" cy="430" r="10" fill="white" stroke="#E0C8B8" stroke-width="1.5"/><circle cx="120" cy="430" r="5" fill="url(#brandG)"/><text x="120" y="458" text-anchor="middle" fill="#D95B28" font-size="11" font-family="Inter,sans-serif" font-weight="700" letter-spacing=".3">PERIMETER</text></g>

        <!-- Alert rings -->
        <g id="alert-rings"></g>

        <!-- Drone -->
        <g id="drone" transform="translate(400,58)">
          <circle r="22" fill="rgba(217,91,40,.12)" stroke="rgba(217,91,40,.25)" stroke-width="1"/>
          <circle r="11" fill="url(#brandG)" filter="url(#droneGlow)"/>
          <circle r="4"  fill="white"/>
          <line x1="0" y1="-11" x2="0"   y2="-20" stroke="#D95B28" stroke-width="1.5"/>
          <line x1="0" y1="11"  x2="0"   y2="20"  stroke="#D95B28" stroke-width="1.5"/>
          <line x1="-11" y1="0" x2="-20" y2="0"   stroke="#D95B28" stroke-width="1.5"/>
          <line x1="11"  y1="0" x2="20"  y2="0"   stroke="#D95B28" stroke-width="1.5"/>
          <circle cx="0"   cy="-20" r="3" fill="white" stroke="#D95B28" stroke-width="1"/>
          <circle cx="0"   cy="20"  r="3" fill="white" stroke="#D95B28" stroke-width="1"/>
          <circle cx="-20" cy="0"   r="3" fill="white" stroke="#D95B28" stroke-width="1"/>
          <circle cx="20"  cy="0"   r="3" fill="white" stroke="#D95B28" stroke-width="1"/>
          <text y="-30" text-anchor="middle" fill="#D95B28" font-size="10" font-family="Inter,sans-serif" font-weight="800" letter-spacing="1.5">DRONE</text>
        </g>
      </svg>

      <div class="controls">
        <button class="btn btn-primary" id="btn-play">&#9654; Play Day</button>
        <button class="btn btn-ghost"   id="btn-prev">&lsaquo;</button>
        <button class="btn btn-ghost"   id="btn-next">&rsaquo;</button>
        <input type="range" id="scrub" min="0" max="26" value="0" step="1" aria-label="Frame scrubber">
        <select id="speed" aria-label="Replay speed">
          <option value="1600">1&times; speed</option>
          <option value="800">2&times; speed</option>
          <option value="400">4&times; speed</option>
        </select>
        <span class="frame-label" id="frame-no">Frame 1 / 27</span>
      </div>
    </div>

    <!-- Live Feed -->
    <div class="panel">
      <div class="panel-header">
        <div class="section-mark brand"></div>
        <div class="panel-title">Live Feed &mdash; What the Drone Sees</div>
      </div>
      <div class="feed-top">
        <span class="feed-time" id="feed-time">00:01</span>
        <span class="feed-divider">/</span>
        <span class="feed-loc"  id="feed-loc">main gate</span>
      </div>
      <div class="caption-block">
        <div class="caption-tag">VLM Caption &mdash; Simulated Frame</div>
        <div class="caption-text" id="feed-caption">&mdash;</div>
      </div>
      <div class="chips" id="feed-chips"></div>
      <div class="tele-grid">
        <div class="tele-cell"><div class="tele-key">Altitude</div><div class="tele-val" id="tele-alt">&mdash;</div></div>
        <div class="tele-cell"><div class="tele-key">Battery</div><div class="tele-val" id="tele-batt">&mdash;</div></div>
        <div class="tele-cell"><div class="tele-key">Latitude</div><div class="tele-val" id="tele-lat">&mdash;</div></div>
        <div class="tele-cell"><div class="tele-key">Longitude</div><div class="tele-val" id="tele-lon">&mdash;</div></div>
      </div>
    </div>

    <!-- Events Log -->
    <div class="panel">
      <div class="panel-header">
        <div class="section-mark green"></div>
        <div class="panel-title">Events Log</div>
        <span class="chip-count brand" id="ev-count">&mdash;</span>
      </div>
      <div class="filters">
        <input class="filter-input" id="ev-search" type="text" placeholder="Filter by object &mdash; Ford F150, person, dog&hellip;">
        <select class="filter-select" id="ev-loc">
          <option value="">All Locations</option>
          <option>main gate</option><option>garage</option><option>driveway</option>
          <option>garden</option><option>perimeter</option>
        </select>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Time</th><th>Location</th><th>Object</th><th>Type</th><th>Note</th></tr></thead>
          <tbody id="ev-body"></tbody>
        </table>
      </div>
      <div class="empty-msg" id="ev-empty" style="display:none">No events match this filter.</div>
    </div>
  </div>

  <!-- RIGHT -->
  <div>
    <div class="panel">
      <div class="panel-header">
        <div class="section-mark red"></div>
        <div class="panel-title">Security Alerts</div>
        <span class="chip-count red" id="al-count">&mdash;</span>
      </div>
      <div id="alerts"></div>
      <div class="info-note">Tap an alert to jump the replay to that frame.<br>Cooldowns: 30 min loitering, 180 min unknown vehicle.</div>
    </div>

    <div class="panel">
      <div class="panel-header">
        <div class="section-mark purple"></div>
        <div class="panel-title">Tracked Subjects</div>
        <span class="chip-count muted" id="tr-count">&mdash;</span>
      </div>
      <div id="tracks"></div>
      <div class="info-note" style="margin-top:10px">Same label within 6 hours = one track.<br>Tap to jump to first sighting.</div>
    </div>

    <div class="panel">
      <div class="panel-header">
        <div class="section-mark brand"></div>
        <div class="panel-title">Ask the Agent</div>
      </div>
      <div class="ask-row">
        <input class="ask-input" id="ask-q" type="text" placeholder="Ask anything about today&rsquo;s patrol&hellip;" value="How many times did the blue Ford F150 enter?">
        <button class="btn btn-primary" id="ask-btn">Ask</button>
      </div>
      <div class="suggest">
        <button class="suggest-btn" data-q="What objects were in the video?">What objects were detected?</button>
        <button class="suggest-btn" data-q="Were there any alerts?">Any alerts today?</button>
        <button class="suggest-btn" data-q="What happened at the main gate?">Main gate activity?</button>
        <button class="suggest-btn" data-q="Show all truck events">All truck events</button>
        <button class="suggest-btn" data-q="Track the dark SUV">Track dark SUV</button>
      </div>
      <div id="answer"><span class="answer-label">Agent Response</span><span id="answer-text"></span></div>
    </div>

    <div class="panel">
      <div class="panel-header">
        <div class="section-mark amber"></div>
        <div class="panel-title">Day Summary</div>
      </div>
      <div class="summary-card" id="summary">&mdash;</div>
    </div>

    <div class="panel">
      <div class="panel-header">
        <div class="section-mark info"></div>
        <div class="panel-title">Objects Detected Today</div>
      </div>
      <div id="obj-counts"></div>
    </div>
  </div>

</div>

<footer>
  <div class="fb-footer-logo">
    <div class="fb-footer-mark">
      <svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round">
        <circle cx="12" cy="12" r="3" fill="#fff" stroke="none"/>
        <line x1="12" y1="9" x2="12" y2="4"/><line x1="12" y1="15" x2="12" y2="20"/>
        <line x1="9" y1="12" x2="4" y2="12"/><line x1="15" y1="12" x2="20" y2="12"/>
      </svg>
    </div>
    FlytBase Drone Security Analyst
  </div><br>
  <b>Manthan Kadam</b> &mdash; FlytBase AI Engineer Assignment &mdash; Python standard library only<br>
  <b>Note:</b> perception is simulated &mdash; each frame is a text caption (the output a vision-language model would produce).<br>
  In production, <b>detect_objects()</b> swaps for a real VLM (BLIP/CLIP or YOLO-World); the pipeline downstream is unchanged.
</footer>

</div>
<script>
const LOC={"main gate":[400,58],"driveway":[400,190],"garage":[590,190],"garden":[215,340],"perimeter":[120,430]};
let frames=[],events=[],idx=0,timer=null;
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
function updateScrub(){const el=$("scrub"),pct=(el.value/el.max*100).toFixed(1)+"%";el.style.setProperty("--pct",pct)}
function load(){
  Promise.all([
    fetch("/api/frames").then(r=>r.json()),
    fetch("/api/overview").then(r=>r.json())
  ]).then(([fd,d])=>{
    frames=fd.frames;
    $("st-frames").textContent=d.frames;$("st-events").textContent=d.events;
    $("st-alerts").textContent=d.alerts;$("st-high").textContent=d.high_alerts;
    $("st-locs").textContent=d.locations;$("summary").textContent=d.summary;
    $("al-count").textContent=d.alerts+" total \xb7 "+d.high_alerts+" HIGH";
    $("alerts").innerHTML=d.alerts_list.map(a=>
      `<div class="alert-card ${a.severity}" data-frame="${a.frame_no}" onclick="jump(${a.frame_no})">
        <div class="alert-indicator"><div class="sev-icon"></div></div>
        <div><span class="sev-label">${a.severity}</span>
          <div class="alert-msg">${esc(a.message)}</div>
          <div class="alert-meta">${a.timestamp} &middot; ${esc(a.location)} &middot; <code class="rule-id">${esc(a.rule_id)}</code></div>
        </div>
      </div>`).join("");
    const maxN=Math.max(...d.object_counts.map(c=>c.n),1);
    $("obj-counts").innerHTML=d.object_counts.map(c=>
      `<div class="obj-row">
        <div class="obj-name" title="${esc(c.label)}">${esc(c.label)}</div>
        <div class="bar-track"><div class="bar-fill" style="width:${(c.n/maxN*100).toFixed(1)}%"></div></div>
        <div class="obj-count">${c.n}&times;</div>
      </div>`).join("");
    $("tr-count").textContent=d.multi_tracks.length+" multi-sighting \xb7 "+d.tracks+" total";
    $("tracks").innerHTML=d.multi_tracks.map(t=>{
      const first=t.events[0];
      const timeline=t.events.map(e=>`<b>${e.timestamp}</b> at ${esc(e.location)}`).join(" &rarr; ");
      const alertTag=t.alerts.length?`<div class="track-alert-tag">${t.alerts.length} alert &mdash; ${esc(t.alerts[0].message)}</div>`:"";
      return `<div class="track-card" onclick="jump(${first.frame_no})">
        <div class="track-top">
          <span class="track-name">${esc(t.object_label)}</span>
          <span class="type-pill ${t.object_type}">${t.object_type}</span>
          <span class="sighting-pill">${t.sightings}&times;</span>
        </div>
        <div class="track-span">${t.first_seen} &rarr; ${t.last_seen}</div>
        <div class="track-timeline">${timeline}</div>${alertTag}
      </div>`;
    }).join("");
    events=[];frames.forEach(f=>f.events.forEach(e=>events.push(e)));
    renderEvents();
    renderAll();
  });
}
function renderAll(){showFrame(idx)}
function showFrame(i){
  idx=i;const item=frames[i];if(!item)return;const f=item.frame;
  $("frame-no").textContent="Frame "+f.frame_no+" / "+frames.length;
  $("scrub").value=i;updateScrub();
  $("feed-time").textContent=f.timestamp;$("feed-loc").textContent=f.location;
  $("feed-caption").textContent=f.caption;
  $("tele-alt").textContent=f.altitude_m.toFixed(0)+" m";
  $("tele-batt").textContent=f.battery_pct+"%";
  $("tele-lat").textContent=f.lat.toFixed(4);$("tele-lon").textContent=f.lon.toFixed(4);
  $("map-status").textContent=f.location+"  \xb7  "+f.timestamp;
  $("tele-head").innerHTML=
    `<div class="tele-pill"><div class="dot-sm"></div>ALT <b>&nbsp;${f.altitude_m.toFixed(0)} m</b></div>
     <div class="tele-pill"><div class="dot-sm"></div>BATT <b>&nbsp;${f.battery_pct}%</b></div>
     <div class="tele-pill"><div class="dot-sm"></div>GPS <b>&nbsp;${f.lat.toFixed(4)}, ${f.lon.toFixed(4)}</b></div>`;
  const pos=LOC[f.location]||[400,260];
  $("drone").setAttribute("transform",`translate(${pos[0]},${pos[1]})`);
  $("alert-rings").innerHTML=item.alerts.map(a=>{
    const p=LOC[a.location]||[400,260];
    return `<circle cx="${p[0]}" cy="${p[1]}" r="14" fill="none" stroke="#F43F5E" stroke-width="2.5">
      <animate attributeName="r" values="14;46" dur="1.6s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.9;0" dur="1.6s" repeatCount="indefinite"/>
    </circle>
    <circle cx="${p[0]}" cy="${p[1]}" r="20" fill="none" stroke="#FB7185" stroke-width="1" opacity="0.5">
      <animate attributeName="r" values="20;54" dur="1.6s" begin="0.4s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.4;0" dur="1.6s" begin="0.4s" repeatCount="indefinite"/>
    </circle>`;
  }).join("");
  $("feed-chips").innerHTML=item.events.length
    ?item.events.map(e=>`<span class="chip ${e.object_type}">${esc(e.object_label)} &middot; ${esc(e.object_type)} &middot; 0.90</span>`).join("")
    :`<span class="chip none">No objects detected in this frame</span>`;
  document.querySelectorAll(".alert-card").forEach(el=>el.classList.toggle("flash",+el.dataset.frame===f.frame_no));
  document.querySelectorAll("#ev-body tr").forEach(tr=>tr.classList.toggle("current",+tr.dataset.frame===f.frame_no));
}
function jump(frameNo){
  const i=frames.findIndex(f=>f.frame.frame_no===frameNo);
  if(i>=0){stop();showFrame(i)}
  window.scrollTo({top:0,behavior:"smooth"});
}
function play(){
  if(timer){stop();return}
  $("btn-play").innerHTML="&#9646;&#9646; Pause";
  const speed=+$("speed").value;
  timer=setInterval(()=>{if(idx>=frames.length-1){stop();return}showFrame(idx+1)},speed);
}
function stop(){
  if(timer){clearInterval(timer);timer=null}
  $("btn-play").innerHTML="&#9654; Play Day";
}
function renderEvents(){
  const q=($("ev-search").value||"").toLowerCase();
  const loc=$("ev-loc").value;
  const rows=events.filter(e=>
    (!q||(e.object_label+" "+e.object_type+" "+(e.note||"")).toLowerCase().includes(q))&&
    (!loc||e.location===loc));
  $("ev-count").textContent=rows.length+" shown \xb7 "+events.length+" total";
  $("ev-empty").style.display=rows.length?"none":"block";
  $("ev-body").innerHTML=rows.map(e=>
    `<tr data-frame="${e.frame_no}" onclick="jump(${e.frame_no})">
      <td class="time-cell">${e.timestamp}</td>
      <td>${esc(e.location)}</td><td>${esc(e.object_label)}</td>
      <td><span class="type-pill ${e.object_type}">${e.object_type}</span></td>
      <td style="color:var(--dim);font-size:12px">${esc(e.note||"")}</td>
    </tr>`).join("");
}
function ask(q){
  const box=$("answer"),text=$("answer-text");
  box.style.display="block";text.textContent="Processing query\u2026";
  fetch("/api/ask?q="+encodeURIComponent(q)).then(r=>r.json()).then(d=>{text.textContent=d.answer});
}
$("btn-play").onclick=play;
$("btn-prev").onclick=()=>{stop();showFrame(Math.max(0,idx-1))};
$("btn-next").onclick=()=>{stop();showFrame(Math.min(frames.length-1,idx+1))};
$("scrub").oninput=e=>{stop();showFrame(+e.target.value);updateScrub()};
$("ev-search").oninput=renderEvents;$("ev-loc").onchange=renderEvents;
$("ask-btn").onclick=()=>ask($("ask-q").value);
$("ask-q").addEventListener("keydown",e=>{if(e.key==="Enter")ask($("ask-q").value)});
document.querySelectorAll(".suggest-btn").forEach(b=>b.onclick=()=>{$("ask-q").value=b.dataset.q;ask(b.dataset.q)});
load();
</script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# HTTP server
# ---------------------------------------------------------------------------

class DashboardHandler(BaseHTTPRequestHandler):
    agent = None  # set by make_server()

    def log_message(self, *args):  # keep the console quiet
        pass

    def _send_json(self, payload, status=200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, body):
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        agent = self.agent
        if path in ("/", "/index.html"):
            self._send_html(DASHBOARD_HTML)
        elif path == "/api/overview":
            self._send_json(overview(agent))
        elif path == "/api/frames":
            self._send_json({"frames": frame_view(agent)})
        elif path == "/api/tracks":
            self._send_json({"tracks": agent.get_tracks()})
        elif path == "/api/events":
            q = parse_qs(parsed.query)
            rows = agent.query_events(
                object_label=q.get("object", [None])[0],
                time_from=q.get("from", [None])[0],
                time_to=q.get("to", [None])[0],
                location=q.get("location", [None])[0],
            )
            self._send_json({"events": rows})
        elif path == "/api/ask":
            q = parse_qs(parsed.query).get("q", [""])[0]
            self._send_json({"question": q, "answer": agent.ask(q)})
        else:
            self.send_response(404)
            self.end_headers()


def make_server(port=8000, db_path: str = DB_PATH):
    """Build the agent (fresh day) and return (server, agent)."""
    agent = build_agent(db_path)
    handler = type("BoundHandler", (DashboardHandler,), {"agent": agent})
    server = HTTPServer(("127.0.0.1", port), handler)
    return server, agent


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Drone Security Analyst Agent — live patrol dashboard")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    server, agent = make_server(port=args.port)
    print(f"Dashboard live: http://localhost:{args.port}")
    print(f"Day loaded: {agent.count_frames()} frames, "
          f"{len(agent.query_events())} events, {len(agent.get_alerts())} alerts.")
    print("Press Ctrl-C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        agent.close()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
