"""Live end-to-end check through the deployed website (uses AI credits: about 8 agent calls).

  .venv/bin/python tools/live_check.py
"""
import json
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).parent.parent
env = dict(l.split("=", 1) for l in (ROOT / ".env").read_text().splitlines() if "=" in l and not l.startswith("#"))
sec = json.loads((ROOT / ".secrets.json").read_text())
B = env["NEARMISS_API_URL"].rstrip("/") + "/app/"
SITE = {"X-Site-Code": sec["site_code"]}


def post(path, body, headers=SITE):
    t = time.time()
    r = requests.post(B + path, json=body, headers=headers, timeout=180)
    return r.status_code, r.json(), round(time.time() - t, 1)


def report(text, answer=None):
    body = {"text": text, "shift": "night", **({"answer": answer} if answer else {})}
    c, u, s = post("understand", body)
    if u.get("question"):
        print(f"  [{s}s] question: {u['question']}")
        return u
    c, f, s2 = post("file", {"ticket": u["ticket"]})
    print(f"  [{s}+{s2}s] {f['report_id']} {f['verdict']} · {u['asset_id']} · history {f.get('history')}")
    return f


def main():
    tok = requests.post(B + "login", json={"code": list(sec["codes_shown_once"].values())[0]}, timeout=60).json()["token"]
    manager = {"Authorization": "Bearer " + tok}
    line = "Night shift. Strong gas smell near the condensate pump again. The safety valve is still off for testing, and the day shift didn't know."
    report(line)
    f = report(line, answer="Pump A.")
    hindi = report("टैंक 401 का लेवल गेज फिर से अटक गया, हमें हाथ से डिप करना पड़ा। हाई लेवल अलार्म का टेस्ट दो महीने से नहीं हुआ है।")
    for rid in (f["report_id"], hindi["report_id"]):
        c, p, s = post("prepare", {"report_id": rid})
        d = requests.get(B + "report/" + rid, headers=manager, timeout=60).json()
        text = d["brief"].get("text", "")
        try:
            b = json.loads(text[text.index("{"):text.rindex("}") + 1])
            print(f"\n{rid} brief in {s}s, parsed OK:\n" + json.dumps(b, ensure_ascii=False, indent=1)[:1800])
        except Exception as e:
            print(f"\n{rid} brief NOT JSON ({e}):\n{text[:600]}")


if __name__ == "__main__":
    main()
