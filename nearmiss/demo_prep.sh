#!/bin/bash
# Run right before recording or a tester session: wakes the engine, resets the demo data, checks each agent answers.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
set -a; source .env; set +a
PY=.venv/bin/python
export NEARMISS_NO_TRACING=1
WEB="${NEARMISS_API_URL%/api}/api"

echo "1/4 Engine and website"
for i in 1 2 3; do curl -s -m 40 "$WEB/health" >/dev/null && break || sleep 3; done
curl -s -m 30 -o /dev/null -w "    worker page %{http_code} · " "$WEB/worker"
curl -s -m 30 -o /dev/null -w "manager page %{http_code}\n" "$WEB/manager"

echo "2/4 Reset demo data (removes everything filed through NearMiss)"
$PY orchestrator.py reset | grep -q '"status": "reset"' && echo "    reset done"

echo "3/4 Wake each agent"
$PY - <<'PYEOF'
import os
from dotenv import load_dotenv
load_dotenv(".env")
from agents import Foundry
f = Foundry()
checks = {"nearmiss-intake": "Coffee spilled on the control building stairs.", "nearmiss-precedent": "**Verdict: WATCH** (score 30)",
          "nearmiss-recorder": "STATUS", "nearmiss-replay": "REPLAY surfside",
          "nearmiss-brief": "Report id: NM-0906\n\nPattern agent result: WATCH\n\nPrecedent agent result:\nNo precedent search needed for this verdict."}
bad = 0
for name, text in checks.items():
    try:
        print(f"    {name:20} ok  {f.run(name, text)['seconds']}s", flush=True)
    except Exception as e:
        bad += 1
        print(f"    {name:20} FAILED  {str(e)[:80]}", flush=True)
f.close()
os._exit(1 if bad else 0)
PYEOF

echo "    resetting Foundry memory to its starting entries"
$PY orchestrator.py memory --reset | sed 's/^/    /'

echo "    warming the phone's photo path (reads a photo, files nothing)"
WEB="$WEB" $PY - <<'PYEOF'
import base64, json, os, requests
site = json.load(open(".secrets.json"))["site_code"]
image = "data:image/png;base64," + base64.b64encode(open("private/equipment_tag_P-101.png", "rb").read()).decode()
for attempt in range(1, 4):
    try:
        r = requests.post(os.environ["WEB"] + "/app/understand", timeout=25, headers={"X-Site-Code": site},
                          json={"text": "Warm-up photo, please ignore.", "image": image})
        print(f"    photo path ok ({r.status_code}, {r.elapsed.total_seconds():.1f}s, try {attempt})")
        break
    except requests.RequestException:
        print(f"    no answer on try {attempt}, trying again")
PYEOF

echo "4/4 Starting point"
curl -s -m 30 -H "x-functions-key: $NEARMISS_API_KEY" "$NEARMISS_API_URL/warnings/open?limit=1" \
    | $PY -c "import json,sys; d=json.load(sys.stdin); print('    open warnings:', d['open_warnings'], '· overdue:', d['overdue'], '·', d['by_verdict'])"
echo "Ready. Links and codes: private/links.txt and .secrets.json"
