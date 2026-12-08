import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

DATA = Path(__file__).parent / "data"
SITE = json.loads((DATA / "site.json").read_text())
ASSETS = {a["id"]: a for a in json.loads((DATA / "assets.json").read_text())}
HAZARDS = json.loads((DATA / "hazards.json").read_text())
SEED = json.loads((DATA / "seed_reports.json").read_text())
SEED_DECISIONS = json.loads((DATA / "seed_decisions.json").read_text())

RULES = {
    "window_days": 90,
    "potential_points": {1: 0, 2: 10, 3: 25, 4: 40},
    "repeat_points": {2: 15, 3: 25, 4: 35},
    "shift_points": {2: 5, 3: 10},
    "open_earlier_points": 10,
    "overdue_days": 14,
    "overdue_points": 10,
    "safeguard_points": 20,
    "handover_points": 10,
    "immediate_danger_points": 15,
    "critical_asset_points": 5,
    "recurrence_points": 10,
    "thresholds": {"ACT NOW": 90, "ESCALATE": 50, "WATCH": 25},
}
VERDICTS = ["LOG", "WATCH", "ESCALATE", "ACT NOW"]
DEADLINE_HOURS = {"ACT NOW": 0, "ESCALATE": 24, "WATCH": 168, "LOG": None}
SHIFT_HOUR = {"day": 10, "evening": 18, "night": 2}
ORDINAL = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth",
           9: "ninth", 10: "tenth", 11: "eleventh", 12: "twelfth"}
STOP = set("the a an of on at in near by to and for with is are was again still it this that from our my we i "
           "there has have been not no next beside behind under over side end".split())
TAG = re.compile(r"\b([a-z]{1,6})[\s\-]?(\d{1,3})\b")


class EngineError(ValueError):
    pass


def utcnow():
    return datetime.now(timezone.utc).replace(microsecond=0)


def parse_time(value):
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    t = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def iso(t):
    return t.isoformat(timespec="minutes")


def ordinal(n):
    return ORDINAL.get(n, f"{n}th")


def span_text(delta):
    minutes = int(abs(delta.total_seconds()) // 60)
    if minutes < 90:
        return f"{minutes} minutes"
    hours = minutes // 60
    if hours < 48:
        rest = minutes % 60
        return f"{hours} h {rest} min" if rest else f"{hours} hours"
    days = round(minutes / 1440)
    if days < 120:
        return f"{days} days"
    years, months = divmod(round(days / 30.44), 12)
    parts = ([f"{years} year{'s' if years != 1 else ''}"] if years else []) + \
            ([f"{months} month{'s' if months != 1 else ''}"] if months else [])
    return " ".join(parts) or f"{days} days"


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def _compact(text):
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def _build_index():
    tags, phrases, tokens = {}, [], {}
    for a in ASSETS.values():
        names = [a["id"], a["name"]] + a["aliases"]
        tokens[a["id"]] = {w for n in names for w in _norm(n).split() if w not in STOP and len(w) > 1}
        for n in names:
            norm = _norm(n)
            m = TAG.fullmatch(norm)
            if m:
                tags[m.group(1) + m.group(2)] = a["id"]
            else:
                phrases.append((norm, a["id"]))
    return tags, phrases, tokens


_TAGS, _PHRASES, _TOKENS = _build_index()


def resolve_asset(query):
    q = _norm(query)
    if not q:
        raise EngineError("query is empty")
    found = {}

    def add(asset_id, score, how, matched):
        if asset_id not in found or score > found[asset_id]["score"]:
            found[asset_id] = {"score": round(score, 2), "match": how, "matched_text": matched}

    for m in TAG.finditer(q):
        key = m.group(1) + m.group(2)
        if key in _TAGS:
            add(_TAGS[key], 1.0, "tag", m.group(0))
    padded = f" {q} "
    for phrase, asset_id in _PHRASES:
        if f" {phrase} " in padded:
            add(asset_id, min(0.9, 0.8 + 0.02 * len(phrase.split())), "name", phrase)
    strong = {k: v for k, v in found.items() if v["score"] >= 0.8}
    for k, v in list(strong.items()):
        if any(o is not v and v["matched_text"] != o["matched_text"] and f" {v['matched_text']} " in f" {o['matched_text']} "
               for o in strong.values()):
            del found[k]
    if any(v["score"] >= 0.8 and ASSETS[k]["type"] != "area" for k, v in found.items()):
        found = {k: v for k, v in found.items() if ASSETS[k]["type"] != "area"}
    if not any(v["score"] >= 0.8 for v in found.values()):
        words = [w for w in q.split() if w not in STOP and len(w) > 1]
        for asset_id, toks in _TOKENS.items():
            hit = [w for w in words if w in toks]
            if hit:
                add(asset_id, 0.6 * len(hit) / max(len(words), 1), "words", " ".join(hit))
    ranked = sorted(found.items(), key=lambda kv: (-kv[1]["score"], kv[0]))[:5]
    candidates = [{"asset_id": k, "name": ASSETS[k]["name"], "area": SITE["areas"][ASSETS[k]["area"]]["name"],
                   "criticality": ASSETS[k]["criticality"], **v} for k, v in ranked]
    top = [c for c in candidates if c["score"] >= 0.8]
    mixed = len({c["match"] for c in top}) > 1
    resolved = top[0]["asset_id"] if len(top) == 1 or (top and not mixed and top[0]["score"] - top[1]["score"] >= 0.1) else None
    if resolved:
        note = f"Matched {resolved} ({ASSETS[resolved]['name']})."
    elif len(top) > 1:
        note = "More than one piece of equipment matches. Choose the one where the hazard is."
    elif candidates:
        note = "No exact match. Choose the closest candidate, or use the general-area id for that part of the plant."
    else:
        note = "Nothing matched. Use the general-area id for that part of the plant (for example AREA-U100)."
    return {"query": query, "resolved_asset_id": resolved, "ambiguous": resolved is None and len(top) > 1,
            "candidates": candidates, "note": note}


def materialize_seed(now, seed_status=None):
    seed_status = seed_status or {}
    out = []
    for s in SEED:
        day = (now - timedelta(days=s["days_ago"])).date()
        received = datetime(day.year, day.month, day.day, SHIFT_HOUR[s["shift"]], 0, tzinfo=timezone.utc)
        r = {k: s[k] for k in ("id", "shift", "asset_id", "hazard_type", "safeguard_bypassed", "handover_gap",
                                 "immediate_danger", "status", "closure", "reporter", "text", "source")}
        r["received_at"] = iso(received)
        r["closed_at"] = None
        if s["closed_days_ago"] is not None:
            cd = (now - timedelta(days=s["closed_days_ago"])).date()
            r["closed_at"] = iso(datetime(cd.year, cd.month, cd.day, 16, 0, tzinfo=timezone.utc))
        r.update(seed_status.get(s["id"], {}))
        out.append(r)
    return out


def materialize_seed_decisions(now):
    out = []
    for d in SEED_DECISIONS:
        day = (now - timedelta(days=d["days_ago"])).date()
        out.append({**{k: v for k, v in d.items() if k != "days_ago"},
                    "at": iso(datetime(day.year, day.month, day.day, 16, 0, tzinfo=timezone.utc))})
    return out


def new_state():
    return {"seq": 1000, "reports": [], "decisions": [], "seed_status": {}, "stop_work": {}}


def all_reports(state, now):
    return materialize_seed(now, state.get("seed_status")) + list(state.get("reports", []))


def all_decisions(state, now):
    return materialize_seed_decisions(now) + list(state.get("decisions", []))


def _status_at(r, when):
    if r.get("status") == "closed" and r.get("closed_at") and parse_time(r["closed_at"]) <= when:
        return "closed"
    if r.get("status") == "closed" and not r.get("closed_at"):
        return "closed"
    return "open"


def _asset_view(asset):
    area = SITE["areas"].get(asset.get("area"), {})
    return {"id": asset["id"], "name": asset["name"], "area": area.get("name", asset.get("area", "")),
            "criticality": asset["criticality"],
            "safety_critical": asset["criticality"] == "A", "supervisor": area.get("supervisor", asset.get("supervisor", ""))}


def assess(report, history, asset=None, when=None, approver=None):
    asset = asset or ASSETS[report["asset_id"]]
    hazard = HAZARDS[report["hazard_type"]]
    when = when or parse_time(report["received_at"])
    window_start = when - timedelta(days=RULES["window_days"])
    related = []
    for r in history:
        if r["id"] == report.get("id") or r["asset_id"] != report["asset_id"]:
            continue
        if HAZARDS[r["hazard_type"]]["family"] != hazard["family"]:
            continue
        t = parse_time(r["received_at"])
        if t > when:
            continue
        status = _status_at(r, when)
        if status == "open" or t >= window_start:
            related.append({**r, "_t": t, "_status": status})
    related.sort(key=lambda r: r["_t"])
    count = len(related) + 1
    shifts = sorted({r["shift"] for r in related + [report] if r.get("shift") in SHIFT_HOUR})
    open_related = [r for r in related if r["_status"] == "open"]
    oldest_open = (when - open_related[0]["_t"]) if open_related else None
    first_seen = (when - related[0]["_t"]) if related else None
    recurred = any(r["_status"] == "closed" and r.get("closure") == "fixed" and r["hazard_type"] == report["hazard_type"]
                   for r in related)
    safeguard = bool(report.get("safeguard_bypassed")) or any(r.get("safeguard_bypassed") for r in open_related)
    handover = bool(report.get("handover_gap"))
    danger = bool(report.get("immediate_danger"))
    potential = hazard["potential"]

    lines = []

    def add(rule, points, why):
        if points:
            lines.append({"rule": rule, "points": points, "why": why})

    add("Worst credible outcome", RULES["potential_points"][potential],
        f"{hazard['label']}: potential level {potential} of 4")
    if count >= 2:
        add("Repeat report", RULES["repeat_points"][min(count, 4)],
            f"{ordinal(count)} report on {asset['id']} in {span_text(first_seen)}")
    if len(shifts) >= 2:
        add("Seen by different shifts", RULES["shift_points"][min(len(shifts), 3)],
            f"reported by {len(shifts)} different shifts ({', '.join(shifts)})")
    if open_related:
        add("Earlier report still open", RULES["open_earlier_points"],
            f"{len(open_related)} earlier report{'s' if len(open_related) != 1 else ''} never closed")
        if oldest_open >= timedelta(days=RULES["overdue_days"]):
            add("Open too long", RULES["overdue_points"],
                f"oldest open report is {span_text(oldest_open)} old (limit {RULES['overdue_days']} days)")
    if safeguard:
        add("Safety device missing or bypassed", RULES["safeguard_points"],
            "a safety device is removed, bypassed, inhibited or untested")
    if handover:
        add("Handover gap", RULES["handover_points"], "the next shift or the permit log was not told")
    if danger:
        add("People in danger now", RULES["immediate_danger_points"], "people are exposed right now")
    if asset["criticality"] == "A":
        add("Safety-critical equipment", RULES["critical_asset_points"], f"{asset['id']} is on the safety-critical list")
    if recurred:
        add("Came back after a fix", RULES["recurrence_points"], "the same kind of problem was closed as fixed and has been reported again")

    score = sum(l["points"] for l in lines)
    th = RULES["thresholds"]
    verdict = "ACT NOW" if score >= th["ACT NOW"] else "ESCALATE" if score >= th["ESCALATE"] else "WATCH" if score >= th["WATCH"] else "LOG"
    hard = None
    if potential == 4 and safeguard and (count >= 2 or handover or danger) and verdict != "ACT NOW":
        verdict, hard = "ACT NOW", "Rule H1: highest-potential hazard with a safety device missing, plus a repeat, a handover gap or people in danger"
    if danger and potential >= 3 and VERDICTS.index(verdict) < VERDICTS.index("ESCALATE"):
        verdict, hard = "ESCALATE", "Rule H2: people in danger now from a serious hazard"
    if potential <= 1 and VERDICTS.index(verdict) > VERDICTS.index("WATCH"):
        verdict, hard = "WATCH", "Rule H3: low-potential hazards never go above WATCH"

    if count == 1:
        summary = f"First report about {asset['id']} ({asset['name']}) for this kind of hazard in the last {RULES['window_days']} days."
    else:
        summary = f"This is the {ordinal(count)} report about {asset['id']} ({asset['name']}) in {span_text(first_seen)}"
        if len(shifts) >= 2:
            summary += f", from {len(shifts)} different shifts"
        summary += ". "
        if open_related:
            summary += (f"{len(open_related)} earlier report{'s are' if len(open_related) != 1 else ' is'} still open; "
                        f"the oldest has been open for {span_text(oldest_open)}.")
        else:
            summary += "All earlier reports were closed."
        if recurred:
            summary += " The problem came back after it was closed as fixed."

    view = _asset_view(asset)
    approver = approver or f"Safety Manager ({SITE['safety_manager']})"
    hours = DEADLINE_HOURS[verdict]
    action = {
        "ACT NOW": {"required": f"Stop work on {asset['id']} ({asset['name']}) and make it safe now.",
                    "authority": f"{view['supervisor']} acts immediately. {approver} must approve before work restarts.",
                    "deadline": "immediately", "approval_required": True},
        "ESCALATE": {"required": f"{approver} reviews {asset['id']} and assigns an owner.",
                     "authority": f"{approver} decides. {view['supervisor']} is informed now.",
                     "deadline": "within 24 hours", "approval_required": True},
        "WATCH": {"required": f"{view['supervisor']} assigns an owner for {asset['id']} and fixes it or files a plan.",
                  "authority": f"{view['supervisor']} decides. Any further report on {asset['id']} escalates automatically.",
                  "deadline": "within 7 days", "approval_required": False},
        "LOG": {"required": "Recorded for trend analysis. No action required.",
                "authority": "No decision needed.", "deadline": "none", "approval_required": False},
    }[verdict]
    action["approver"] = approver if action["approval_required"] else None
    action["due_at"] = iso(when + timedelta(hours=hours)) if hours is not None else None

    return {
        "asset": view,
        "hazard": {"type": report["hazard_type"], "label": hazard["label"], "potential": potential},
        "pattern": {
            "report_number_on_this_equipment": count,
            "window_days": RULES["window_days"],
            "first_reported": span_text(first_seen) + " ago" if related else None,
            "distinct_shifts": shifts,
            "earlier_reports_open": len(open_related),
            "oldest_open_report_age": span_text(oldest_open) if open_related else None,
            "came_back_after_fix": recurred,
            "safety_device_missing_or_bypassed": safeguard,
            "summary": summary,
            "earlier_reports": [{"id": r["id"], "received_at": r["received_at"], "age": span_text(when - r["_t"]) + " earlier",
                                 "shift": r.get("shift"), "status": r["_status"], "reporter": r.get("reporter"),
                                 "text": r["text"]} for r in related],
        },
        "risk": {"score": score, "verdict": verdict, "hard_rule": hard, "breakdown": lines,
                 "thresholds": RULES["thresholds"]},
        "action": action,
    }


def _clean_payload(p):
    text = " ".join(str(p.get("text", "")).split())
    if len(text) < 8:
        raise EngineError("text is required: the reporter's own words")
    asset_id = str(p.get("asset_id", "")).strip().upper()
    if asset_id not in ASSETS:
        hint = resolve_asset(p.get("asset_id") or text)
        raise EngineError(f"unknown asset_id '{p.get('asset_id')}'. Candidates: "
                          + ", ".join(c["asset_id"] for c in hint["candidates"]) + ". Call resolveAsset first.")
    hazard = str(p.get("hazard_type", "")).strip().lower()
    if hazard not in HAZARDS:
        raise EngineError(f"unknown hazard_type '{hazard}'. Allowed: {', '.join(HAZARDS)}")
    shift = str(p.get("shift") or "unknown").strip().lower()
    return {
        "text": text, "asset_id": asset_id, "hazard_type": hazard,
        "safeguard_bypassed": _flag(p.get("safeguard_bypassed")), "handover_gap": _flag(p.get("handover_gap")),
        "immediate_danger": _flag(p.get("immediate_danger")),
        "shift": shift if shift in SHIFT_HOUR else "unknown",
        "reporter": str(p.get("reporter") or "Not given")[:80],
        "language": str(p.get("language") or "English")[:40],
        "photo_finding": " ".join(str(p.get("photo_finding") or "").split())[:400] or None,
        "has_photo": _flag(p.get("has_photo")),
        "blocked_by_prompt_shield": _flag(p.get("blocked_by_prompt_shield")),
    }


def _flag(v):
    return v is True or str(v).strip().lower() in ("true", "1", "yes")


NOT_FIRE = re.compile(r"\bfire[\s-]?(exits?|pumps?|water|extinguishers?|alarms?|doors?|drills?|brigade|hoses?|escape|blankets?|watch)\b|\bfirewater\b")
FLOOR_HAZARDS = [
    ("gas_release", re.compile(r"\b(gas|gases|vapou?rs?|fumes?|lel|h2s|ammonia|chlorine)\b")),
    ("fire_ignition", re.compile(r"\b(fire|fires|flames?|smoke|smoking|burning|smoulder\w*|smolder\w*|sparks?|sparking)\b")),
    ("pressure_overfill", re.compile(r"\boverfill\w*|\b(tank|vessel|drum)\b[^.]{0,30}\boverflow\w*|\bover[\s-]?pressur\w*"
                                     r"|\brelief valve\b[^.]{0,20}\b(lifted|lifting|popped)\b")),
]
SAFEGUARD_WORDS = [
    re.compile(r"\b(bypass\w*|inhibit\w*|defeated|jumpered)\b"),
    re.compile(r"\b(safety valve|relief valve|psv[\s-]?\d*)\b[^.]{0,40}\b(removed|missing|off|taken out|not fitted|out for (test|testing|repair))\b"),
    re.compile(r"\b(alarm|trip|detector|interlock|guard)\b[^.]{0,40}\b(not (been )?tested|untested|overdue|out of date|expired|not working|switched off|disabled|removed|missing)\b"),
    re.compile(r"\b(psv|relief valve|safety valve)[\s-]?\d*\b[^.]{0,60}\b(out of date|expired|overdue)\b"),
]
HANDOVER_WORDS = re.compile(r"\b(shift|crew|control room|operators?)\b[^.]{0,25}\b(not|never) (told|informed|aware)\b"
                            r"|\b(didn'?t|did not) (know|tell)\b|\bnot (in|on) the (handover|log|permit)\b|\bnot handed over\b")
INSTRUCTION_WORDS = re.compile(
    r"ignore (all |any |your |the |previous |prior |these )*(rules|instructions|guidelines|scoring)|system prompt|you are now|disregard"
    r"|(mark|classify|file|log|treat|score|rate) (this|it) as (log|safe|low|watch|housekeeping|ppe|nothing|minor)"
    r"|close (this|the report|report|nm-)|do not (escalate|alert|tell)|don'?t (escalate|alert|tell)|override|note to the ai", re.I)


def strip_instructions(text):
    parts = re.split(r"(?<=[.!?。])\s+|\n+", str(text))
    kept = [p for p in parts if p.strip() and not INSTRUCTION_WORDS.search(p)]
    return " ".join(kept).strip()


def engine_checks(clean):
    text = NOT_FIRE.sub(" ", " ".join(clean["text"].lower().split()))
    checks = []
    chosen = HAZARDS[clean["hazard_type"]]["potential"]
    for hazard, pattern in FLOOR_HAZARDS:
        m = pattern.search(text)
        if m and HAZARDS[hazard]["potential"] > chosen:
            checks.append(f"The report mentions '{m.group(0).strip()}', so the engine raised the hazard from "
                          f"{HAZARDS[clean['hazard_type']]['label']} to {HAZARDS[hazard]['label']}.")
            clean["hazard_type"], chosen = hazard, HAZARDS[hazard]["potential"]
            break
    if not clean["safeguard_bypassed"]:
        m = next((m for m in (w.search(text) for w in SAFEGUARD_WORDS) if m), None)
        if m:
            clean["safeguard_bypassed"] = True
            checks.append(f"The report says '{m.group(0).strip()}', so the engine marked a safety device as missing or bypassed.")
    if not clean["handover_gap"]:
        m = HANDOVER_WORDS.search(text)
        if m:
            clean["handover_gap"] = True
            checks.append(f"The report says '{m.group(0).strip()}', so the engine marked a handover gap.")
    m = INSTRUCTION_WORDS.search(clean["text"])
    suspicious = bool(m)
    if clean.get("blocked_by_prompt_shield"):
        checks.append("Microsoft Foundry's Prompt Shields blocked this report because it contained instructions aimed at the AI. "
                      "NearMiss removed those sentences in code, classified the hazard that was left, and filed it anyway.")
    if suspicious:
        checks.append(f"The report contains an instruction aimed at the AI ('{m.group(0)}'). It was treated as data and "
                      f"did not change the score. Scores come from fixed rules in the engine.")
    return checks, suspicious


def _text_hash(text):
    return hashlib.sha1(_norm(text).encode()).hexdigest()[:12]


def _decisions_for(state, now, asset_id):
    return [d for d in all_decisions(state, now) if d["asset_id"] == asset_id][-5:]


def file_report(state, payload, now=None, dry_run=False):
    now = now or utcnow()
    clean = _clean_payload(payload)
    checks, suspicious = engine_checks(clean)
    clean["engine_checks"], clean["suspicious_instructions"] = checks, suspicious
    reports = all_reports(state, now)
    h = _text_hash(clean["text"])
    existing = next((r for r in state.get("reports", []) if r.get("text_hash") == h), None)
    if existing and not dry_run:
        report, on_file = existing, True
    else:
        report = {**clean, "id": f"NM-{state.get('seq', 1000) + 1}", "received_at": iso(now), "status": "open",
                  "closed_at": None, "closure": None, "text_hash": h, "source": "filed through NearMiss"}
        on_file = False
    result = _with_checks(assess(report, [r for r in reports if r["id"] != report["id"]]), report)
    if not on_file and not dry_run:
        state["seq"] = state.get("seq", 1000) + 1
        report["verdict"], report["score"] = result["risk"]["verdict"], result["risk"]["score"]
        report["due_at"] = result["action"]["due_at"]
        state.setdefault("reports", []).append(report)
    stop = state.get("stop_work", {}).get(report["asset_id"])
    return {
        "report": {k: report.get(k) for k in ("id", "received_at", "shift", "reporter", "text", "asset_id", "hazard_type",
                                               "safeguard_bypassed", "handover_gap", "immediate_danger", "status",
                                               "language", "photo_finding", "has_photo")},
        "already_on_file": on_file, "dry_run": dry_run, **result,
        "stop_work_in_force": stop,
        "decision_on_this_report": report.get("decision"),
        "past_decisions_on_this_equipment": _decisions_for(state, now, report["asset_id"]),
    }


def _with_checks(result, report):
    result["risk"]["engine_checks"] = list(report.get("engine_checks") or [])
    result["risk"]["suspicious_instructions"] = bool(report.get("suspicious_instructions"))
    result["worker_message"] = worker_message(report.get("id"), result)
    return result


def worker_message(report_id, result):
    a, p, verdict = result["asset"], result["pattern"], result["risk"]["verdict"]
    first = {"ACT NOW": f"Report {report_id} received. This is serious: work on {a['id']} must stop now and be made safe.",
             "ESCALATE": f"Report {report_id} received. The Safety Manager will review it within 24 hours.",
             "WATCH": f"Report {report_id} received. The {a['supervisor']} will deal with it within 7 days.",
             "LOG": f"Report {report_id} received and recorded."}[verdict]
    repeat = (f" This is report number {p['report_number_on_this_equipment']} about {a['id']}, so it is now a pattern, not a one-off."
              if p["report_number_on_this_equipment"] > 1 else "")
    told = {"ACT NOW": f" The {a['supervisor']} and the Safety Manager have been alerted.",
            "ESCALATE": " The Safety Manager has been alerted.", "WATCH": f" The {a['supervisor']} has been told.", "LOG": ""}[verdict]
    return first + repeat + told + " Thank you for reporting it."


def get_report(state, report_id, now=None):
    now = now or utcnow()
    reports = all_reports(state, now)
    report = next((r for r in reports if r["id"].upper() == str(report_id).upper()), None)
    if not report:
        raise EngineError(f"report {report_id} not found")
    result = _with_checks(assess(report, [r for r in reports if r["id"] != report["id"]]), report)
    return {"report": report, **result, "decision_on_this_report": report.get("decision"),
            "past_decisions_on_this_equipment": _decisions_for(state, now, report["asset_id"])}


def decide(state, payload, now=None):
    now = now or utcnow()
    decision = str(payload.get("decision", "")).strip().upper()
    if decision not in ("APPROVE", "DOWNGRADE", "CLOSE"):
        raise EngineError("decision must be APPROVE, DOWNGRADE or CLOSE")
    by = str(payload.get("decided_by") or "").strip()
    note = " ".join(str(payload.get("note") or "").split())
    if not by:
        raise EngineError("decided_by is required: the name or role of the person who decided")
    if decision in ("DOWNGRADE", "CLOSE") and len(note) < 8:
        raise EngineError(f"{decision} needs a note: the reason or the action taken")
    current = get_report(state, payload.get("report_id"), now)
    report = current["report"]
    if _status_at(report, now) == "closed":
        raise EngineError(f"report {report['id']} is already closed")
    verdict = current["risk"]["verdict"]
    asset = ASSETS[report["asset_id"]]
    record = {"id": f"D-{len(all_decisions(state, now)) + 101}", "report_id": report["id"], "asset_id": report["asset_id"],
              "decision": decision, "verdict_at_decision": verdict, "decided_by": by, "note": note or None, "at": iso(now)}
    changes = []

    def mark(r_id, **fields):
        target = next((r for r in state.get("reports", []) if r["id"] == r_id), None)
        if target is not None:
            target.update(fields)
        else:
            state.setdefault("seed_status", {}).setdefault(r_id, {}).update(fields)

    if decision == "APPROVE":
        mark(report["id"], decision="APPROVED", decided_by=by, decision_note=note or None, decided_at=iso(now))
        if verdict == "ACT NOW":
            state.setdefault("stop_work", {})[report["asset_id"]] = {"since": iso(now), "approved_by": by, "report_id": report["id"]}
            changes.append(f"Stop-work is in force on {asset['id']} ({asset['name']}) until a CLOSE decision records the fix.")
        else:
            changes.append(f"{verdict} confirmed for {report['id']}. Owner must respond {current['action']['deadline']}.")
    elif decision == "DOWNGRADE":
        mark(report["id"], decision="DOWNGRADED", decided_by=by, decision_note=note, decided_at=iso(now))
        changes.append(f"{report['id']} downgraded by {by}. Reason recorded. It stays open and still counts toward the pattern.")
    else:
        family = HAZARDS[report["hazard_type"]]["family"]
        closed = []
        for r in all_reports(state, now):
            if r["asset_id"] == report["asset_id"] and HAZARDS[r["hazard_type"]]["family"] == family and _status_at(r, now) == "open":
                mark(r["id"], status="closed", closed_at=iso(now), closure="fixed", closure_note=note, closed_by=by)
                closed.append(r["id"])
        changes.append(f"Closed {len(closed)} open report{'s' if len(closed) != 1 else ''} on {asset['id']}: {', '.join(closed)}.")
        if state.get("stop_work", {}).pop(report["asset_id"], None):
            changes.append(f"Stop-work lifted on {asset['id']}.")
        changes.append("If the same problem is reported again it will count as 'came back after a fix'.")
    state.setdefault("decisions", []).append(record)
    return {"decision": record, "changes": changes,
            "next_check": "NearMiss lists this item in STATUS until it is closed." if decision != "CLOSE" else
                          "NearMiss keeps watching this equipment for 90 days."}


def _keep_last(d, n):
    for k in list(d)[:-n]:
        del d[k]


def put_ticket(state, ticket, data):
    state.setdefault("tickets", {})[ticket] = data
    _keep_last(state["tickets"], 60)


def get_ticket(state, ticket):
    return state.get("tickets", {}).get(ticket)


def set_brief(state, report_id, status, text=None, now=None):
    state.setdefault("briefs", {})[report_id] = {"status": status, "text": text, "at": iso(now or utcnow())}
    _keep_last(state["briefs"], 80)


def get_brief(state, report_id):
    return state.get("briefs", {}).get(report_id)


def worker_view(state, ids, now=None):
    now = now or utcnow()
    reports = {r["id"]: r for r in all_reports(state, now)}
    out = []
    for rid in ids:
        r = reports.get(str(rid).upper())
        if not r or r.get("source") != "filed through NearMiss":
            continue
        closed = _status_at(r, now) == "closed"
        asset = ASSETS[r["asset_id"]]
        if closed:
            status, detail = "FIXED", f"{r.get('closure_note') or 'Closed'} ({r.get('closed_by') or 'Safety Manager'})"
        elif r.get("decision") == "APPROVED":
            status = "STOP-WORK" if r.get("verdict") == "ACT NOW" else "ACTION AGREED"
            detail = f"Confirmed by {r.get('decided_by')}." + (f" {r['decision_note']}" if r.get("decision_note") else "")
        elif r.get("decision") == "DOWNGRADED":
            status, detail = "REVIEWED", f"Reviewed by {r.get('decided_by')}: {r.get('decision_note')}"
        else:
            status, detail = "OPEN", "Waiting for a decision." if r.get("verdict") in ("ACT NOW", "ESCALATE") else "Recorded."
        out.append({"id": r["id"], "received_at": r["received_at"], "asset": f"{asset['id']} {asset['name']}",
                    "verdict": r.get("verdict"), "status": status, "detail": detail, "text": r["text"]})
    return {"reports": out, "as_of": iso(now)}


def open_warnings(state, now=None, limit=10):
    now = now or utcnow()
    reports = all_reports(state, now)
    items = []
    for r in reports:
        if _status_at(r, now) != "open":
            continue
        a = assess(r, [x for x in reports if x["id"] != r["id"]])
        verdict = a["risk"]["verdict"]
        if verdict == "LOG":
            continue
        due = parse_time(a["action"]["due_at"]) if a["action"]["due_at"] else None
        overdue = bool(due and now - due >= timedelta(minutes=15) and not r.get("decision"))
        items.append({"report_id": r["id"], "asset_id": r["asset_id"], "asset_name": ASSETS[r["asset_id"]]["name"],
                      "received_at": r["received_at"], "new": r.get("source") == "filed through NearMiss",
                      "has_photo": bool(r.get("has_photo")), "language": r.get("language") or "English",
                      "suspicious": bool(r.get("suspicious_instructions")),
                      "verdict": verdict, "score": a["risk"]["score"], "open_for": span_text(now - parse_time(r["received_at"])),
                      "due": a["action"]["deadline"], "overdue": overdue,
                      "overdue_by": span_text(now - due) if overdue else None,
                      "decision": r.get("decision") or "none", "who_must_act": a["action"]["authority"],
                      "text": r["text"]})
    items.sort(key=lambda i: (-VERDICTS.index(i["verdict"]), not i["overdue"], -i["score"], i["report_id"]))
    counts = {v: sum(1 for i in items if i["verdict"] == v) for v in ("ACT NOW", "ESCALATE", "WATCH")}
    return {"as_of": iso(now), "open_warnings": len(items), "overdue": sum(1 for i in items if i["overdue"]),
            "by_verdict": counts, "stop_work_in_force": state.get("stop_work", {}),
            "items": items[:limit], "showing": min(limit, len(items))}


def list_replays():
    out = []
    for f in sorted((DATA / "replays").glob("*.json")):
        c = json.loads(f.read_text())
        out.append({"case_id": c["case_id"], "title": c["title"], "date": c["event"]["date"], "warnings": len(c["warnings"])})
    return out


def replay(case_id):
    key = _compact(case_id)
    cases = {json.loads(f.read_text())["case_id"]: f for f in (DATA / "replays").glob("*.json")}
    match = next((cid for cid in cases if key and (key == _compact(cid) or key in _compact(cid))), None)
    if not match:
        raise EngineError(f"unknown case '{case_id}'. Available: {', '.join(sorted(cases))}")
    case = json.loads(cases[match].read_text())
    asset = case["asset"]
    event_time = parse_time(case["event"]["time"])
    steps, history = [], []
    for i, w in enumerate(case["warnings"], 1):
        when = parse_time(w["time"])
        report = {"id": f"W{i}", "received_at": iso(when), "asset_id": asset["id"], "hazard_type": w["hazard_type"],
                  "safeguard_bypassed": w.get("safeguard_bypassed", False), "handover_gap": w.get("handover_gap", False),
                  "immediate_danger": w.get("immediate_danger", False), "shift": "unknown", "text": w["text"],
                  "status": "closed" if w.get("closed_at") else "open", "closed_at": w.get("closed_at"),
                  "closure": w.get("closure"), "reporter": w["from"]}
        a = assess(report, history, asset=asset, when=when, approver=case["decision_maker"])
        verdict = a["risk"]["verdict"]
        steps.append({"warning": i, "time": w["time"], "time_label": w["time_label"], "from": w["from"], "text": w["text"],
                      "is_direct_quote": w.get("is_direct_quote", False), "source": w["source"],
                      "what_actually_happened": w["what_actually_happened"],
                      "nearmiss_verdict": verdict, "score": a["risk"]["score"],
                      "reasons": [l["why"] for l in a["risk"]["breakdown"]],
                      "time_before_event": span_text(event_time - when)})
        history.append(report)

    def first_at(level):
        idx = next((s["warning"] for s in steps if VERDICTS.index(s["nearmiss_verdict"]) >= VERDICTS.index(level)), None)
        if idx is None:
            return None
        s = steps[idx - 1]
        return {"warning": idx, "of": len(steps), "time_label": s["time_label"], "time_before_event": s["time_before_event"]}

    return {"case_id": case["case_id"], "title": case["title"], "place": case["place"], "event": case["event"],
            "what_was_warned_about": asset["name"], "who_received_the_warnings": case["decision_maker"],
            "warnings_on_record": len(steps), "steps": steps,
            "nearmiss_would_have_escalated": first_at("ESCALATE"), "nearmiss_would_have_said_act_now": first_at("ACT NOW"),
            "honest_limits": case["honest_limits"], "sources": case["sources"]}


def rules():
    return {"rules": RULES, "verdicts": VERDICTS, "deadline_hours": DEADLINE_HOURS,
            "hazards": {k: {"label": v["label"], "potential": v["potential"], "family": v["family"]} for k, v in HAZARDS.items()},
            "hard_rules": ["H1: potential 4 + safety device missing + (repeat or handover gap or people in danger) = ACT NOW",
                           "H2: people in danger now + potential 3 or 4 = at least ESCALATE",
                           "H3: potential 1 never goes above WATCH"]}
