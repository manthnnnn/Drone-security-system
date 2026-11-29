#!/bin/bash
# run_demo.sh — One-command demo of the Drone Security Analyst Agent.
# Use this while recording the demo video: it runs the full day, shows the
# key queries, runs the test suite, and checks the dashboard.
set -e
cd "$(dirname "$0")"

echo "================ 1. PROCESS THE DAY ================"
python3 drone_agent.py run

echo
echo "================ 2. QUERY: ALL FORD F150 EVENTS ================"
python3 drone_agent.py query --object "Ford F150"

echo
echo "================ 3. ALL ALERTS ================"
python3 drone_agent.py alerts

echo
echo "================ 3b. TRACKED SUBJECTS ================"
python3 drone_agent.py tracks

echo
echo "================ 4. ASK A QUESTION ================"
python3 drone_agent.py ask "How many times did the blue Ford F150 enter?"
python3 drone_agent.py ask "What objects were in the video?"

echo
echo "================ 5. TESTS ================"
python3 -u test_agent.py 2>&1 | grep -E "^(Ran |OK|FAILED|ERROR)"

echo
echo "================ 6. DASHBOARD ================"
python3 -u dashboard.py --port 8000 > /tmp/dashboard.log 2>&1 &
DASH_PID=$!
# Wait until the server answers (up to 15 s), then show its real numbers.
for i in $(seq 1 15); do
  if curl -s -m 2 http://127.0.0.1:8000/api/overview > /tmp/overview.json; then break; fi
  sleep 1
done
python3 -c \
  "import json; d=json.load(open('/tmp/overview.json')); print(f\"Dashboard live: {d['frames']} frames, {d['events']} events, {d['alerts']} alerts ({d['high_alerts']} HIGH). Open http://localhost:8000\")"
echo "Dashboard is running in the background (PID $DASH_PID). Stop it with: kill $DASH_PID"
