import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")


def setup_tracing():
    if os.getenv("AZURE_EXPERIMENTAL_ENABLE_GENAI_TRACING") != "true" or os.getenv("NEARMISS_NO_TRACING") == "1":
        return None
    from azure.ai.projects.telemetry import AIProjectInstrumentor
    from azure.monitor.opentelemetry import configure_azure_monitor
    from opentelemetry import trace
    configure_azure_monitor(connection_string=os.environ["APPLICATIONINSIGHTS_CONNECTION_STRING"],
                            disable_logging=True, disable_metrics=True)
    AIProjectInstrumentor().instrument()
    return trace.get_tracer("nearmiss")


TRACER = setup_tracing()

from agents import MANAGER, Foundry, parse_json  # noqa: E402

RUNS = ROOT / "runs"
REPORT_ID = re.compile(r"\bNM-\d{4}\b")
EQUIPMENT_ID = re.compile(r"\b(?:AREA-[A-Z0-9]+|[A-Z]{1,3}-\d{3})\b")
NEEDS_HUMAN = ("ESCALATE", "ACT NOW")


class _NoSpan:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def set_attribute(self, *a):
        pass


def span(name):
    return TRACER.start_as_current_span(name) if TRACER else _NoSpan()


def say(msg=""):
    print(msg, flush=True)


def api(method, path, **kwargs):
    r = requests.request(method, os.environ["NEARMISS_API_URL"] + path,
                         headers={"x-functions-key": os.environ["NEARMISS_API_KEY"]}, timeout=60, **kwargs)
    try:
        data = r.json()
    except ValueError:
        raise RuntimeError(f"engine API returned HTTP {r.status_code}: {r.text[:200]}") from None
    if r.status_code >= 400:
        raise RuntimeError(data.get("error", r.text))
    return data


def format_brief(text):
    try:
        b = parse_json(text)
    except Exception:
        return text
    lines = [b.get("headline", "")]
    if b.get("translation"):
        lines.append(f"Translation: {b['translation']}")
    p = b.get("precedent")
    if p:
        lines += [f"\nThis has happened before: {p.get('case')} ({p.get('deaths')})", f"  Same warning signs: {p.get('match')}",
                  f"  Lesson: {p.get('lesson')}  [{p.get('source')}]"]
    if b.get("action"):
        lines.append(f"\nAction now: {b['action']}")
    lines += [f"  {r}" for r in b.get("rules", [])]
    if b.get("notice"):
        lines.append("\nNotice to send:\n  " + b["notice"].replace("\n", "\n  "))
    lines += ["\nFrom memory:"] + [f"  - {m}" for m in b.get("memory", [])] if b.get("memory") else []
    if b.get("decision"):
        lines.append(f"\nDecision: {b['decision']}")
    return "\n".join(lines)


def verify_brief(text, facts):
    allowed_reports = {facts["report"]["id"]} | {e["id"] for e in facts["pattern"]["earlier_reports"]}
    allowed_reports |= {d["report_id"] for d in facts["past_decisions_on_this_equipment"]}
    allowed_equipment = {facts["asset"]["id"]}
    for source in [facts["report"]["text"]] + [e["text"] for e in facts["pattern"]["earlier_reports"]]:
        allowed_equipment |= set(EQUIPMENT_ID.findall(source))
    checks = []
    for rid in sorted(set(REPORT_ID.findall(text))):
        checks.append((f"report id {rid}", rid in allowed_reports))
    for eid in sorted(set(EQUIPMENT_ID.findall(text))):
        checks.append((f"equipment id {eid}", eid in allowed_equipment))
    for m in re.finditer(r"[Ss]core\s*(?:of\s*|is\s*|:\s*)?\**(\d{1,3})\b", text):
        checks.append((f"score {m.group(1)}", int(m.group(1)) == facts["risk"]["score"]))
    verdicts = set(re.findall(r"\b(ACT NOW|ESCALATE|WATCH)\b", text.split("\n", 1)[0]))
    for v in verdicts:
        checks.append((f"headline verdict {v}", v == facts["risk"]["verdict"]))
    wrong = [label for label, ok in checks if not ok]
    return {"facts_checked": len(checks), "verified": len(checks) - len(wrong), "unverified": wrong}


def step(f, name, text, record):
    say(f"\n▶ {name} ...")
    with span(f"nearmiss.{name}") as s:
        r = f.run(name, text)
        s.set_attribute("nearmiss.tokens", r["tokens"])
        s.set_attribute("nearmiss.tool_calls", len(r["tool_calls"]))
    say(f"  ✓ {r['seconds']}s · {r['tokens']} tokens · tools: {', '.join(r['tool_calls']) or 'none'}")
    record["steps"].append(r)
    return r


def ask_decision(facts, policy):
    action = facts["action"]
    say(f"\n⏸  HUMAN DECISION REQUIRED: {facts['risk']['verdict']} on {facts['asset']['id']} · approver: {action['approver']}")
    if policy:
        say(f"   decision supplied by flag: {policy}")
        return policy
    answer = input("   Reply APPROVE, DOWNGRADE <reason>, CLOSE <action taken>, or press Enter to leave it pending: ").strip()
    return answer or None


def run_report(text, policy=None, decided_by=MANAGER, pending=False):
    record = {"started_at": datetime.now().isoformat(timespec="seconds"), "mode": "report", "input": text, "steps": []}
    f = Foundry()
    with span("nearmiss.report_run") as root:
        intake = step(f, "nearmiss-intake", text, record)
        structured = parse_json(intake["output"])
        record["intake"] = structured
        say(f"  → {structured['asset_id']} · {structured['hazard_type']} · safety device missing={structured['safeguard_bypassed']} "
            f"· handover gap={structured['handover_gap']} · danger now={structured['immediate_danger']}")

        pattern = step(f, "nearmiss-pattern", json.dumps(structured), record)
        found = REPORT_ID.search(pattern["output"])
        if not found:
            raise RuntimeError("the Pattern agent did not file the report:\n" + pattern["output"])
        report_id = found.group(0)
        facts = api("GET", f"/reports/{report_id}")
        verdict = facts["risk"]["verdict"]
        record["report_id"], record["engine"] = report_id, {"risk": facts["risk"], "pattern": facts["pattern"], "action": facts["action"]}
        root.set_attribute("nearmiss.report_id", report_id)
        root.set_attribute("nearmiss.verdict", verdict)
        root.set_attribute("nearmiss.score", facts["risk"]["score"])
        say(f"  → {report_id} · {verdict} (score {facts['risk']['score']}) · {facts['pattern']['summary']}")

        precedent_text = "No precedent search needed for this verdict."
        if verdict in NEEDS_HUMAN:
            precedent_text = step(f, "nearmiss-precedent", pattern["output"], record)["output"]

        brief = step(f, "nearmiss-brief", f"Report id: {report_id}\n\nPattern agent result:\n{pattern['output']}\n\n"
                                          f"Precedent agent result:\n{precedent_text}", record)
        record["brief"] = brief["output"]
        record["verification"] = verify_brief(brief["output"], facts)
        v = record["verification"]
        root.set_attribute("nearmiss.facts_verified", f"{v['verified']}/{v['facts_checked']}")
        say("\n" + "=" * 78 + "\n" + format_brief(brief["output"]) + "\n" + "=" * 78)
        say(f"Facts check: {v['verified']}/{v['facts_checked']} ids, scores and verdicts match the engine"
            + (f" · NOT VERIFIED: {', '.join(v['unverified'])}" if v["unverified"] else ""))

        record["outcome"] = verdict
        if facts["action"]["approval_required"] and not facts.get("decision_on_this_report"):
            decision = None if pending else ask_decision(facts, policy)
            if decision:
                recorded = step(f, "nearmiss-recorder", f"{decision}\nReport id: {report_id}\nDecided by: {decided_by}", record)
                record["decision_text"], record["recorded"] = decision, recorded["output"]
                say("\n" + recorded["output"])
                root.set_attribute("nearmiss.decision", decision.split()[0].upper())
                record["outcome"] = f"{verdict} · {decision.split()[0].upper()}"
                if os.getenv("NEARMISS_MEMORY_ENABLED") == "true":
                    try:
                        f.remember(f"{datetime.now():%d %B %Y}: {facts['risk']['verdict']} on {facts['asset']['id']} "
                                   f"({facts['asset']['name']}), report {report_id}. {facts['pattern']['summary']} "
                                   f"Decision by {decided_by}: {decision}")
                        say("  🧠 decision saved to Foundry memory")
                    except Exception as e:
                        say(f"  memory write skipped: {str(e)[:80]}")
            else:
                record["outcome"] = f"{verdict} · PENDING DECISION"
    return finish(record, f)


def run_simple(agent, text, mode):
    record = {"started_at": datetime.now().isoformat(timespec="seconds"), "mode": mode, "input": text, "steps": []}
    f = Foundry()
    with span(f"nearmiss.{mode}_run"):
        out = step(f, agent, text, record)
    say("\n" + "=" * 78 + "\n" + out["output"] + "\n" + "=" * 78)
    record["output"], record["outcome"] = out["output"], mode.upper()
    return finish(record, f)


def finish(record, f):
    f.close()
    record["finished_at"] = datetime.now().isoformat(timespec="seconds")
    record["total_tokens"] = sum(s["tokens"] for s in record["steps"])
    record["total_seconds"] = round(sum(s["seconds"] for s in record["steps"]), 1)
    RUNS.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    (RUNS / f"{stamp}.json").write_text(json.dumps(record, indent=2, default=str))
    say(f"\nOutcome: {record['outcome']} · {record['total_seconds']}s · {record['total_tokens']} tokens · saved runs/{stamp}.json")
    return record


def run_workflow(messages):
    from agents import WORKFLOW_NAME
    f = Foundry()
    oa = f.client.get_openai_client(timeout=150, max_retries=0)
    conv = oa.conversations.create()
    ref = {"agent_reference": {"name": WORKFLOW_NAME, "type": "agent_reference"}}
    for msg in messages:
        say(f"\n>>> {msg}")
        started, final = datetime.now(), None
        for ev in oa.responses.create(input=msg, conversation=conv.id, extra_body=ref, stream=True):
            if ev.type.endswith("output_item.done"):
                d = ev.item.model_dump()
                secs = round((datetime.now() - started).total_seconds(), 1)
                if ev.item.type == "workflow_action":
                    say(f"  [{secs}s] step done: {d.get('action_id')}")
                elif ev.item.type == "message":
                    text = " ".join(c.get("text", "") for c in d.get("content", []) if isinstance(c, dict))
                    say(f"  [{secs}s] {text.splitlines()[0][:150] if text else ''}")
            if ev.type in ("response.completed", "response.incomplete", "response.failed"):
                final = ev.response
        say(f"  == {final.status if final else 'no response'}")
    f.close()


def reset_memory():
    from agents import MEMORY_SCOPE, MEMORY_STORE
    from setup_foundry import SEED_MEMORIES
    f = Foundry()
    stores = f.client.beta.memory_stores
    seeds = {content[:60] for _, content in SEED_MEMORIES}
    kept, removed = set(), 0
    for m in list(stores.list_memories(MEMORY_STORE, scope=MEMORY_SCOPE)):
        d = m.as_dict()
        head = str(d.get("content", ""))[:60]
        if head in seeds and head not in kept:
            kept.add(head)
        else:
            stores.delete_memory(MEMORY_STORE, d.get("memory_id") or d.get("id"))
            removed += 1
    for kind, content in SEED_MEMORIES:
        if content[:60] not in kept:
            f.remember(content, kind=kind)
    say(f"memory reset: removed {removed}, kept {len(kept)} starting entries, re-added {len(SEED_MEMORIES) - len(kept)}")
    f.close()


def show_memory():
    from agents import MEMORY_SCOPE, MEMORY_STORE
    f = Foundry()
    say(f"🧠 Foundry memory store '{MEMORY_STORE}' · scope '{MEMORY_SCOPE}'\n")
    items = list(f.client.beta.memory_stores.list_memories(MEMORY_STORE, scope=MEMORY_SCOPE))
    for m in items:
        text = " ".join(str(getattr(m, "content", "")).split())
        say(f"  [{getattr(m, 'kind', '')}] {text[:170]}{'…' if len(text) > 170 else ''}")
    say(f"\n  {len(items)} memories")
    f.close()


def main():
    p = argparse.ArgumentParser(description="NearMiss: no safety warning goes unanswered")
    sub = p.add_subparsers(dest="mode", required=True)
    r = sub.add_parser("report", help="file a hazard report in the worker's own words")
    r.add_argument("text")
    r.add_argument("--approve", action="store_true")
    r.add_argument("--downgrade", metavar="REASON")
    r.add_argument("--close", metavar="ACTION_TAKEN")
    r.add_argument("--pending", action="store_true", help="leave the decision open without asking")
    r.add_argument("--by", default=MANAGER)
    rp = sub.add_parser("replay", help="replay a real case: itaewon, beirut or surfside")
    rp.add_argument("case")
    sub.add_parser("status", help="list every warning that is still open")
    d = sub.add_parser("decide", help="record a decision on a filed report")
    d.add_argument("report_id")
    d.add_argument("decision", choices=["APPROVE", "DOWNGRADE", "CLOSE"])
    d.add_argument("note", nargs="?", default="")
    d.add_argument("--by", default=MANAGER)
    w = sub.add_parser("workflow", help="send one or more messages to the Foundry workflow in one conversation")
    w.add_argument("messages", nargs="+")
    sub.add_parser("reset", help="remove everything filed through NearMiss and restore the imported history")
    sub.add_parser("health")
    mem = sub.add_parser("memory", help="show Foundry memory; --reset keeps only the five starting entries")
    mem.add_argument("--reset", action="store_true")
    sub.add_parser("deploy")
    a = p.parse_args()

    if a.mode == "report":
        policy = ("APPROVE" if a.approve else f"DOWNGRADE {a.downgrade}" if a.downgrade
                  else f"CLOSE {a.close}" if a.close else None)
        run_report(a.text, policy=policy, decided_by=a.by, pending=a.pending)
    elif a.mode == "replay":
        run_simple("nearmiss-replay", f"REPLAY {a.case}", "replay")
    elif a.mode == "status":
        run_simple("nearmiss-recorder", "STATUS", "status")
    elif a.mode == "decide":
        run_simple("nearmiss-recorder", f"{a.decision} {a.note}\nReport id: {a.report_id}\nDecided by: {a.by}", "decision")
    elif a.mode == "workflow":
        try:
            run_workflow(a.messages)
        except Exception as e:
            if "workflow_retired" not in str(e):
                raise
            say("Microsoft retired Foundry workflows on 1 December 2026, so the portal workflow no longer runs.\n"
                "The same agents run in the same order from code: use the website, or 'orchestrator.py report \"...\"'.")
    elif a.mode == "reset":
        say(json.dumps(api("POST", "/reset"), indent=2))
    elif a.mode == "health":
        say(json.dumps(api("GET", "/health"), indent=2))
    elif a.mode == "memory":
        reset_memory() if a.reset else show_memory()
    elif a.mode == "deploy":
        f = Foundry()
        say(f"Deployed: {f.deploy()}")
        f.close()


def flush_traces():
    if TRACER:
        from opentelemetry import trace
        trace.get_tracer_provider().force_flush(15000)


if __name__ == "__main__":
    code = 0
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        code = 1
    finally:
        flush_traces()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(code)
