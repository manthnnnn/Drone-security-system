"""make_diagram.py — Draw the system architecture diagram (architecture.png).

Run:  python3 make_diagram.py
Needs: matplotlib (already installed system-wide).
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

fig, ax = plt.subplots(figsize=(10, 12), facecolor="#F8FAFC")
ax.set_xlim(0, 10)
ax.set_ylim(0, 12)
ax.axis("off")

TITLE = "FlytBase — Drone Security Analyst Agent Architecture"
ax.text(5, 11.62, TITLE, ha="center", va="center", fontsize=15,
        weight="bold", color="#1A1A1A")
ax.text(5, 11.20,
        "Zero-Dependency Python Prototype (SQLite + HTTP Console)  •  "
        "Perception is Simulated VLM Captions",
        ha="center", va="center", fontsize=9.2, color="#5A5870")


def box(x, y, w, h, title, body, fill="#FFFFFF", edge="#D95B28", title_color="#1A1A1A"):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.04,rounding_size=0.20",
        facecolor=fill, edgecolor=edge, linewidth=1.7,
    ))
    ax.text(x + w / 2, y + h - 0.34, title, ha="center", va="center",
            fontsize=10.8, weight="bold", color=title_color)
    ax.text(x + w / 2, y + h / 2 - 0.22, body, ha="center", va="center",
            fontsize=8.8, color="#334155", linespacing=1.35)


def arrow(x1, y1, x2, y2, color="#D95B28"):
    ax.add_patch(FancyArrowPatch(
        (x1, y1), (x2, y2), arrowstyle="-|>",
        mutation_scale=15, linewidth=1.7, color=color,
    ))


# Row 1 — Docked Drone
box(1.9, 9.80, 6.2, 1.05, "1. Docked Drone Patrol",
    "Streams 27 frames + live telemetry (altitude, battery, GPS, time, zone)\n"
    "Patrols: main gate • driveway • garage • garden • perimeter",
    fill="#FDF0E8", edge="#D95B28", title_color="#B84B1E")

# Row 2 — Ingestion
arrow(5.0, 9.76, 5.0, 9.34)
box(1.9, 8.20, 6.2, 1.08, "2. Frame & Telemetry Ingestion",
    "Joins each frame caption with its exact timestamp, GPS, altitude, and battery\n"
    "Nothing enters the pipeline without time and spatial context",
    fill="#EEF2FF", edge="#3E6F9E", title_color="#1E3A5F")

# Row 3 — Perception
arrow(5.0, 8.16, 5.0, 7.74)
box(1.9, 6.60, 6.2, 1.08, "3. Perception Layer — detect_objects()",
    "Frame caption  ->  structured detections (type, label, confidence=0.90)\n"
    "Simulated VLM in prototype; swap only this function for BLIP / CLIP / YOLO-World",
    fill="#FFFBEB", edge="#D9A441", title_color="#92510A")

# Row 4 — Three parallel processing branches
arrow(5.0, 6.56, 1.85, 6.14)
arrow(5.0, 6.56, 5.0, 6.14)
arrow(5.0, 6.56, 8.15, 6.14)

box(0.45, 4.75, 2.80, 1.32, "4a. Event Logger",
    "Stores every detection\nwith time, zone, note\n(\"Sighting #2\")",
    fill="#F0FDFA", edge="#3A7A65", title_color="#1E5242")

box(3.60, 4.75, 2.80, 1.32, "4b. Alert Engine",
    "Data-driven rules +\nper-(rule, zone) cooldowns\n(30m / 180m) -> HIGH/MED",
    fill="#FFF5F5", edge="#F43F5E", title_color="#9B1C2E")

box(6.75, 4.75, 2.80, 1.32, "4c. Subject Tracker",
    "Links matching labels\nwithin 6 hours into 1 track\n(17 tracks, 5 multi-visit)",
    fill="#F5F3FF", edge="#7C4FA0", title_color="#4C1D95")

arrow(1.85, 4.71, 3.0, 4.24, color="#3A7A65")
arrow(5.00, 4.71, 5.0, 4.24, color="#F43F5E")
arrow(8.15, 4.71, 7.0, 4.24, color="#7C4FA0")

# Row 5 — SQLite Frame Index
box(1.6, 2.98, 6.8, 1.20, "5. Searchable SQLite Frame Index  (drone_security.db)",
    "4 relational tables:  frames  •  events  •  alerts  •  tracks\n"
    "Queryable by object label, time window, and patrol zone",
    fill="#FFFFFF", edge="#3E6F9E", title_color="#1E3A5F")

# Row 6 — Two consumers: CLI + Dashboard / Vercel
arrow(3.6, 2.94, 2.7, 2.49, color="#3E6F9E")
arrow(6.4, 2.94, 7.3, 2.49, color="#D95B28")

box(0.55, 1.15, 4.3, 1.30, "6a. CLI, Q&A & Summary",
    "drone_agent.py run / query / ask / tracks\n"
    "\"How many times did the blue Ford F150 enter?\"\n"
    "One-paragraph daily security summary",
    fill="#F0FDFA", edge="#3A7A65", title_color="#1E5242")

box(5.15, 1.15, 4.3, 1.30, "6b. Live Patrol Console & API",
    "dashboard.py (localhost:8000) + api/index.py\n"
    "Interactive SVG map, 27-frame replay, alerts,\n"
    "REST API (/api/overview, /frames, /ask)",
    fill="#FDF0E8", edge="#D95B28", title_color="#B84B1E")

ax.text(5, 0.45,
        "Production swap: replace detect_objects() with BLIP + CLIP or YOLO-World — "
        "all indexing, tracking, alerting, and UI layers stay unchanged.",
        ha="center", va="center", fontsize=8.8, style="italic", color="#5A5870")

plt.tight_layout()
plt.savefig("architecture.png", dpi=200, bbox_inches="tight", facecolor=fig.get_facecolor())
print("Saved architecture.png")
