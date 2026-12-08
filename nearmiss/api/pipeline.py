"""Runs the NearMiss Foundry agents for the website: the same agents the Foundry workflow uses."""
import json
import os
import re
import time
import uuid

import engine
import service

REPORT_ID = re.compile(r"\bNM-\d{4}\b")
WORKER_REPLY = re.compile(r"\*\*Worker reply:\*\*\s*(.+)", re.S)
_client = None


def _openai():
    global _client
    if _client is None:
        from azure.ai.projects import AIProjectClient
        from azure.identity import DefaultAzureCredential
        project = AIProjectClient(endpoint=os.environ["PROJECT_ENDPOINT"], credential=DefaultAzureCredential(), allow_preview=True)
        _client = (project, project.get_openai_client(timeout=45, max_retries=0))
    return _client[1]


class Blocked(engine.EngineError):
    pass


def run_agent(name, content, attempts=2):
    # A Foundry agent run occasionally stalls; streaming plus one retry recovers. Every agent here is safe to repeat.
    last = None
    for _ in range(attempts):
        started = time.time()
        try:
            final = None
            stream = _openai().responses.create(input=content, stream=True,
                                                extra_body={"agent_reference": {"name": name, "type": "agent_reference"}})
            for ev in stream:
                if ev.type in ("response.completed", "response.incomplete", "response.failed"):
                    final = ev.response
            if final is None or final.status == "failed":
                raise RuntimeError(f"{name} did not complete: {getattr(final, 'error', None)}")
            return {"agent": name, "text": final.output_text, "seconds": round(time.time() - started, 1)}
        except Exception as e:
            if "content_filter" in str(e) or "content management policy" in str(e):
                raise Blocked("Microsoft Foundry's safety filter blocked this message.") from e
            last = e
    raise engine.EngineError(f"The {name.replace('nearmiss-', '')} agent did not answer. Please try again. ({str(last)[:120]})")


def _json(text):
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start:end + 1])


def understand(text, image=None, answer=None, reporter=None, shift=None):
    text = " ".join(str(text or "").split())[:2000]
    if len(text) < 5:
        raise engine.EngineError("Please say or type what you saw.")
    prompt = text if not answer else f"{text}\n\nAnswer to your question: {' '.join(str(answer).split())[:300]}"
    content = prompt
    if image:
        content = [{"role": "user", "content": [{"type": "input_text", "text": prompt},
                                                {"type": "input_image", "image_url": image}]}]
    blocked = False
    try:
        result = run_agent("nearmiss-intake", content)
        if "{" not in result["text"]:
            # Prompt Shields can also answer a blocked message with a short refusal instead of an error
            if not engine.INSTRUCTION_WORDS.search(prompt):
                raise engine.EngineError("NearMiss could not understand that. Please describe what you saw in a sentence.")
            raise Blocked("refused")
    except Blocked:
        cleaned = engine.strip_instructions(prompt)
        if len(cleaned) < 5:
            raise engine.EngineError("Microsoft Foundry's safety filter blocked this message. Please describe only what you saw.")
        blocked = True
        content = cleaned if not image else [{"role": "user", "content": [{"type": "input_text", "text": cleaned},
                                                                          {"type": "input_image", "image_url": image}]}]
        result = run_agent("nearmiss-intake", content)
    facts = _json(result["text"])
    facts["text"] = text
    if blocked:
        facts["blocked_by_prompt_shield"] = True
    question = str(facts.get("question") or "").strip()
    if question and not str(facts.get("asset_id") or "").strip():
        return {"question": question, "language": facts.get("language") or "English", "seconds": result["seconds"]}
    facts["has_photo"] = bool(image)
    if reporter and str(reporter).strip():
        facts["reporter"] = " ".join(str(reporter).split())[:60]
    if shift in ("day", "evening", "night") and facts.get("shift") in (None, "", "unknown"):
        facts["shift"] = shift
    ticket = "T-" + uuid.uuid4().hex[:8].upper()
    service._write(lambda s: engine.put_ticket(s, ticket, facts))
    hazard = engine.HAZARDS.get(facts.get("hazard_type"), {}).get("label", facts.get("hazard_type"))
    return {"ticket": ticket, "asset_id": facts.get("asset_id"), "asset_name": facts.get("asset_name"), "hazard": hazard,
            "language": facts.get("language") or "English", "photo_finding": facts.get("photo_finding") or "",
            "why": facts.get("why", ""), "blocked_by_prompt_shield": blocked, "seconds": result["seconds"]}


def _update_ticket(ticket, **fields):
    def fn(s):
        t = engine.get_ticket(s, ticket)
        if t is not None:
            t.update({k: v for k, v in fields.items() if v is not None})
            for k in [k for k, v in fields.items() if v is None]:
                t.pop(k, None)
    service._write(fn)


def file(ticket):
    # The phone retries when a connection drops, so a repeat must return the first filing, never file twice.
    ticket = str(ticket or "").upper()

    def claim(s):
        t = engine.get_ticket(s, ticket)
        if not t or t.get("filed") or time.time() - t.get("filing_since", 0) < 150:
            return t and dict(t)
        t["filing_since"] = time.time()
        return dict(t, claimed=True)

    t = service._write(claim)
    if not t:
        raise engine.EngineError("This report has expired. Please send it again.")
    if not t.get("claimed"):
        for _ in range(60):
            if t.get("filed"):
                return t["filed"]
            if not t.get("filing_since"):
                raise engine.EngineError("The report could not be filed. Please try again.")
            time.sleep(2)
            t = service._read(lambda s: engine.get_ticket(s, ticket)) or {}
        raise engine.EngineError("The report is still being filed. Check My reports in a minute.")
    facts = {k: v for k, v in t.items() if k not in ("filing_since", "filed", "claimed")}
    try:
        result = _file(facts)
    except Exception:
        _update_ticket(ticket, filing_since=None)
        raise
    _update_ticket(ticket, filed=result)
    return result


def _file(facts):
    result = run_agent("nearmiss-pattern", json.dumps(facts))
    found = REPORT_ID.search(result["text"])
    if not found:
        raise engine.EngineError("The report could not be filed. Please try again.")
    report_id = found.group(0)
    f = service.get_report(report_id)
    reply = WORKER_REPLY.search(result["text"])
    service._write(lambda s: engine.set_brief(s, report_id, "pattern", result["text"]))
    return {"report_id": report_id, "verdict": f["risk"]["verdict"], "score": f["risk"]["score"],
            "asset": f"{f['asset']['id']} {f['asset']['name']}", "summary": f["pattern"]["summary"],
            "report_number": f["pattern"]["report_number_on_this_equipment"],
            "earlier_open": f["pattern"]["earlier_reports_open"], "who": f["action"]["authority"],
            "history": [{"age": e["age"], "status": e["status"], "shift": e["shift"]} for e in f["pattern"]["earlier_reports"]],
            "deadline": f["action"]["deadline"], "engine_checks": f["risk"]["engine_checks"],
            "worker_reply": reply.group(1).strip().split("\n")[0] if reply else f["pattern"]["summary"],
            "seconds": result["seconds"]}


def prepare_brief(report_id, force=False):
    report_id = str(report_id or "").upper()
    state, _ = service.store().load()
    current = engine.get_brief(state, report_id)
    if current and current["status"] == "ready" and not force:
        return current
    if current and current["status"] == "writing":
        age = engine.utcnow() - engine.parse_time(current["at"])
        if age.total_seconds() < 120:
            return current
    pattern_text = current["text"] if current and current["status"] == "pattern" else None
    facts = engine.get_report(state, report_id)
    if not pattern_text:
        pattern_text = _pattern_text(facts)
    service._write(lambda s: engine.set_brief(s, report_id, "writing", pattern_text))
    precedent = "No precedent search needed for this verdict."
    try:
        if facts["risk"]["verdict"] in ("ESCALATE", "ACT NOW"):
            precedent = run_agent("nearmiss-precedent", pattern_text)["text"]
        brief = run_agent("nearmiss-brief", f"Report id: {report_id}\n\nPattern agent result:\n{pattern_text}\n\n"
                                            f"Precedent agent result:\n{precedent}")["text"]
    except Exception:
        service._write(lambda s: engine.set_brief(s, report_id, "pattern", pattern_text))
        raise
    service._write(lambda s: engine.set_brief(s, report_id, "ready", brief))
    return {"status": "ready", "text": brief}


def _pattern_text(f):
    earlier = "\n".join(f"- {e['id']} · {e['age']} · {e['shift']} shift · {e['status']} · \"{e['text']}\""
                        for e in f["pattern"]["earlier_reports"]) or "none"
    why = "\n".join(f"- +{l['points']} {l['rule']}: {l['why']}" for l in f["risk"]["breakdown"])
    checks = "\n".join(f"- Engine check: {c}" for c in f["risk"].get("engine_checks", []))
    return (f"**Report {f['report']['id']}** · {f['asset']['id']} {f['asset']['name']} · {f['hazard']['label']}\n"
            f"**Verdict: {f['risk']['verdict']}** (score {f['risk']['score']})\n**Reported:** {f['report']['text']}\n"
            f"**Pattern:** {f['pattern']['summary']}\n**Earlier reports on this equipment:**\n{earlier}\n"
            f"**Why this score:**\n{why}\n{checks}\n**Required:** {f['action']['required']}")


def remember_decision(facts, decision, by, note):
    if os.getenv("NEARMISS_MEMORY_ENABLED") != "true":
        return False
    from agents_memory import write
    text = (f"{engine.utcnow():%d %B %Y}: {facts['risk']['verdict']} on {facts['asset']['id']} ({facts['asset']['name']}), "
            f"report {facts['report']['id']}. {facts['pattern']['summary']} Decision by {by}: {decision}"
            + (f" - {note}" if note else ""))
    return write(_client[0] if _client else None, text)
