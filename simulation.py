"""
simulation.py — Simulated drone data for the Drone Security Analyst Agent.

This file is the "world" the prototype watches. In the real FlytBase system the
drone would stream live telemetry and real video frames; here we simulate one
full day of monitoring with text captions. Each caption is exactly what a
vision-language model (VLM) would output for a frame — the agent never sees
real pixels in this prototype, it sees VLM-style descriptions, which is the
same input the production pipeline consumes (see README.md, "Honest note on
simulated perception").

One frame = one caption + one telemetry reading.
Telemetry fields: altitude (m), battery (%), GPS position (lat, lon).

Property layout (fixed locations the drone patrols):
  main gate, garage, driveway, garden, perimeter
"""

# One simulated day: 27 frames, 00:01 -> 23:55 IST.
# Each frame is a dict with the fields the drone would report.
FRAMES = [
    {
        "frame_no": 1, "time": "00:01", "location": "main gate",
        "caption": "A person is standing near the main gate at night, facing the property.",
        "altitude_m": 18.0, "battery_pct": 92, "lat": 18.6291, "lon": 73.7998,
    },
    {
        "frame_no": 2, "time": "00:12", "location": "main gate",
        "caption": "The same person is still near the main gate, looking around.",
        "altitude_m": 18.0, "battery_pct": 91, "lat": 18.6291, "lon": 73.7998,
    },
    {
        "frame_no": 3, "time": "00:30", "location": "perimeter",
        "caption": "Empty perimeter fence, no people or vehicles visible.",
        "altitude_m": 22.0, "battery_pct": 90, "lat": 18.6302, "lon": 73.8010,
    },
    {
        "frame_no": 4, "time": "01:05", "location": "driveway",
        "caption": "A stray dog is walking across the driveway.",
        "altitude_m": 15.0, "battery_pct": 89, "lat": 18.6295, "lon": 73.8002,
    },
    {
        "frame_no": 5, "time": "02:20", "location": "garage",
        "caption": "Empty garage entrance, gate closed, no activity.",
        "altitude_m": 15.0, "battery_pct": 88, "lat": 18.6297, "lon": 73.8005,
    },
    {
        "frame_no": 6, "time": "03:00", "location": "main gate",
        "caption": "Empty road outside the main gate at night.",
        "altitude_m": 18.0, "battery_pct": 87, "lat": 18.6291, "lon": 73.7998,
    },
    {
        "frame_no": 7, "time": "05:45", "location": "driveway",
        "caption": "Early morning, empty driveway, lights on at the house.",
        "altitude_m": 15.0, "battery_pct": 86, "lat": 18.6295, "lon": 73.8002,
    },
    {
        "frame_no": 8, "time": "06:10", "location": "main gate",
        "caption": "A white delivery van is entering through the main gate.",
        "altitude_m": 18.0, "battery_pct": 85, "lat": 18.6291, "lon": 73.7998,
    },
    {
        "frame_no": 9, "time": "06:25", "location": "garage",
        "caption": "The white delivery van is parked near the garage, driver unloading boxes.",
        "altitude_m": 15.0, "battery_pct": 84, "lat": 18.6297, "lon": 73.8005,
    },
    {
        "frame_no": 10, "time": "07:30", "location": "garage",
        "caption": "A blue Ford F150 is parked in front of the garage.",
        "altitude_m": 15.0, "battery_pct": 83, "lat": 18.6297, "lon": 73.8005,
    },
    {
        "frame_no": 11, "time": "08:00", "location": "main gate",
        "caption": "A white sedan, the resident car, is leaving through the main gate.",
        "altitude_m": 18.0, "battery_pct": 82, "lat": 18.6291, "lon": 73.7998,
    },
    {
        "frame_no": 12, "time": "08:45", "location": "perimeter",
        "caption": "Empty perimeter, birds on the fence.",
        "altitude_m": 22.0, "battery_pct": 81, "lat": 18.6302, "lon": 73.8010,
    },
    {
        "frame_no": 13, "time": "09:15", "location": "garden",
        "caption": "A gardener is working in the garden with tools.",
        "altitude_m": 12.0, "battery_pct": 80, "lat": 18.6293, "lon": 73.8008,
    },
    {
        "frame_no": 14, "time": "10:40", "location": "driveway",
        "caption": "Empty driveway, house quiet.",
        "altitude_m": 15.0, "battery_pct": 79, "lat": 18.6295, "lon": 73.8002,
    },
    {
        "frame_no": 15, "time": "12:00", "location": "garage",
        "caption": "A blue Ford F150 is spotted at the garage.",
        "altitude_m": 15.0, "battery_pct": 78, "lat": 18.6297, "lon": 73.8005,
    },
    {
        "frame_no": 16, "time": "13:20", "location": "main gate",
        "caption": "A courier on a motorbike is waiting at the main gate.",
        "altitude_m": 18.0, "battery_pct": 77, "lat": 18.6291, "lon": 73.7998,
    },
    {
        "frame_no": 17, "time": "14:05", "location": "driveway",
        "caption": "The courier motorbike is leaving the property.",
        "altitude_m": 15.0, "battery_pct": 76, "lat": 18.6295, "lon": 73.8002,
    },
    {
        "frame_no": 18, "time": "15:30", "location": "garden",
        "caption": "Children playing in the garden.",
        "altitude_m": 12.0, "battery_pct": 75, "lat": 18.6293, "lon": 73.8008,
    },
    {
        "frame_no": 19, "time": "16:45", "location": "main gate",
        "caption": "The white sedan is returning through the main gate.",
        "altitude_m": 18.0, "battery_pct": 74, "lat": 18.6291, "lon": 73.7998,
    },
    {
        "frame_no": 20, "time": "17:15", "location": "garage",
        "caption": "Garage door closing, no vehicles around.",
        "altitude_m": 15.0, "battery_pct": 73, "lat": 18.6297, "lon": 73.8005,
    },
    {
        "frame_no": 21, "time": "18:20", "location": "perimeter",
        "caption": "A person is walking a dog along the perimeter fence.",
        "altitude_m": 22.0, "battery_pct": 72, "lat": 18.6302, "lon": 73.8010,
    },
    {
        "frame_no": 22, "time": "19:00", "location": "driveway",
        "caption": "Empty driveway at dusk, porch light on.",
        "altitude_m": 15.0, "battery_pct": 71, "lat": 18.6295, "lon": 73.8002,
    },
    {
        "frame_no": 23, "time": "20:30", "location": "main gate",
        "caption": "A food delivery rider on a scooter is at the main gate.",
        "altitude_m": 18.0, "battery_pct": 70, "lat": 18.6291, "lon": 73.7998,
    },
    {
        "frame_no": 24, "time": "21:05", "location": "main gate",
        "caption": "An unknown dark SUV is parked outside the main gate.",
        "altitude_m": 18.0, "battery_pct": 69, "lat": 18.6291, "lon": 73.7998,
    },
    {
        "frame_no": 25, "time": "22:10", "location": "driveway",
        "caption": "A person is walking near the garage in the dark.",
        "altitude_m": 15.0, "battery_pct": 68, "lat": 18.6295, "lon": 73.8002,
    },
    {
        "frame_no": 26, "time": "23:30", "location": "main gate",
        "caption": "The dark SUV is still parked outside the main gate.",
        "altitude_m": 18.0, "battery_pct": 67, "lat": 18.6291, "lon": 73.7998,
    },
    {
        "frame_no": 27, "time": "23:55", "location": "perimeter",
        "caption": "Empty perimeter at night, all quiet.",
        "altitude_m": 22.0, "battery_pct": 66, "lat": 18.6302, "lon": 73.8010,
    },
]

# Vehicles the property expects (residents, regular deliveries). Anything else
# is treated as unknown. This is the prototype's tiny "known vehicles" list —
# in production it would come from the owner's app, not from code.
KNOWN_VEHICLES = {
    "blue Ford F150",
    "white delivery van",
    "white sedan (resident car)",
    "courier motorbike",
    "delivery scooter",
}
