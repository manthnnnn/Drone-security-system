"""make_diagram.py — Draw the system architecture diagram (architecture.png).

Run:  python3 make_diagram.py
Needs: matplotlib (already installed system-wide).
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

fig, ax = plt.subplots(figsize=(10, 12))
ax.set_xlim(0, 10)
ax.set_ylim(0, 12)
ax.axis("off")

TITLE = "Drone Security Analyst Agent — System Architecture"
ax.text(5, 11.6, TITLE, ha="center", va="center", fontsize=15, weight="bold")
ax.text(5, 11.15, "Prototype: Python standard library + SQLite  •  Perception is simulated "
        "(VLM captions) — see README.md", ha="center", va="center",
        fontsize=9, style="italic", color="#555555")


def box(x, y, w, h, title, body, color="#e8f0fe", edge="#1a73e8"):
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle="round,pad=0.12,rounding_size=0.25",
                                facecolor=color, edgecolor=edge, linewidth=1.6))
    ax.text(x + w / 2, y + h - 0.42, title, ha="center", va="center",
            fontsize=11, weight="bold")
    ax.text(x + w / 2, y + h / 2 - 0.28, body, ha="center", va="center",
            fontsize=9, color="#333333")


def arrow(x1, y1, x2, y2):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                                 mutation_scale=16, linewidth=1.6, color="#1a73e8"))


# Row 1 — drone
box(2.0, 9.6, 6.0, 1.2, "1. Docked Drone",
    "Video frames + telemetry\n(altitude, battery, GPS, time, location)", "#fce8e6", "#c5221f")
# Row 2 — ingestion
arrow(5, 9.6, 5, 9.25)
box(2.0, 8.0, 6.0, 1.2, "2. Ingestion",
    "Join one frame caption with its\ntelemetry reading", "#e8f0fe", "#1a73e8")
# Row 3 — perception
arrow(5, 8.0, 5, 7.65)
box(2.0, 6.4, 6.0, 1.2, "3. Perception  (simulated VLM)",
    "Caption  →  detect_objects()\nstructured (type, label) detections", "#fef7e0", "#e37400")
# Row 4 — two parallel branches
arrow(5, 6.4, 5, 6.05)
box(0.4, 4.6, 4.4, 1.4, "4a. Event Logger",
    "Every detection stored\nwith time + place", "#e6f4ea", "#137333")
box(5.2, 4.6, 4.4, 1.4, "4b. Alert Engine",
    "Rule engine + cooldowns\nHIGH / MEDIUM alerts", "#fce8e6", "#c5221f")
arrow(2.6, 4.6, 2.6, 4.25)
arrow(7.4, 4.6, 7.4, 4.25)
# Row 5 — SQLite index
box(2.0, 2.9, 6.0, 1.3, "5. Frame Index  (SQLite)",
    "frames  •  events  •  alerts\nquery by time, object, location", "#e8f0fe", "#1a73e8")
# Row 6 — reading the index
arrow(5, 2.9, 5, 2.55)
box(2.0, 1.2, 6.0, 1.3, "6. Query, Q&A & Daily Summary",
    "\"Show all truck events\"  •  \"How many times\n"
    "did the F150 enter?\"  •  one-paragraph summary", "#e6f4ea", "#137333")
# Read-back arrow (index feeds the Q&A layer)
ax.annotate("", xy=(8.3, 2.55), xytext=(8.3, 1.9),
            arrowprops=dict(arrowstyle="-|>", color="#137333", lw=1.4))
ax.text(8.45, 2.2, "reads", fontsize=8, color="#137333", va="center")

ax.text(5, 0.45, "Swap only box 3 for a real VLM (BLIP / CLIP) in production — "
        "the rest of the pipeline is unchanged.",
        ha="center", va="center", fontsize=9, style="italic", color="#555555")

plt.tight_layout()
plt.savefig("architecture.png", dpi=200, bbox_inches="tight")
print("Saved architecture.png")
