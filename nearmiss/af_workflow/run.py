"""Runs the NearMiss workflow in the terminal, showing each node as it runs and pausing for the two human decisions.

  ~/.venvs/nearmiss-af/bin/python af_workflow/run.py "Gas smell near the condensate pump again, safety valve still off."
  ~/.venvs/nearmiss-af/bin/python af_workflow/run.py "..." --answer "Pump A." --decision "APPROVE"
  ~/.venvs/nearmiss-af/bin/python af_workflow/run.py "REPLAY itaewon"
"""
import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from workflow import ApprovalRequest, WorkerQuestion, build  # noqa: E402

LABEL = {}


def show_brief(text):
    try:
        b = json.loads(text[text.index("{"):text.rindex("}") + 1])
    except ValueError:
        return text
    out = [b.get("headline", "")]
    p = b.get("precedent") or {}
    if p:
        out.append(f"This has happened before: {p.get('case')} ({p.get('deaths')}). {p.get('match')}")
    if b.get("action"):
        out.append(f"Action: {b['action']}")
    out += [f"From memory: {m}" for m in b.get("memory", [])]
    return "\n".join(x for x in out if x)


async def main():
    p = argparse.ArgumentParser()
    p.add_argument("message")
    p.add_argument("--answer", help="the worker's answer if NearMiss asks a question")
    p.add_argument("--decision", help="the Safety Manager's decision: APPROVE, DOWNGRADE <reason>, CLOSE <action>, LATER")
    a = p.parse_args()

    wf, started = build(), time.time()
    stream, pending = wf.run(a.message, stream=True), None
    while True:
        pending = {}
        async for ev in stream:
            t = f"{time.time() - started:5.1f}s"
            if ev.type == "executor_invoked":
                print(f"{t}  ▶ {LABEL.get(ev.executor_id, ev.executor_id)}", flush=True)
            elif ev.type == "output":
                print(f"{t}  ◀ {LABEL.get(getattr(ev, 'executor_id', ''), 'output')}:\n{show_brief(str(ev.data))}\n", flush=True)
            elif ev.type == "request_info":
                req = ev.data
                if isinstance(req, WorkerQuestion):
                    print(f"{t}  ⏸ NearMiss asks the worker: {req.question}", flush=True)
                    pending[ev.request_id] = a.answer or input("    worker's answer > ")
                elif isinstance(req, ApprovalRequest):
                    print(f"{t}  ⏸ Decision needed from the Safety Manager: {req.verdict} on {req.report_id} (score {req.score})\n"
                          f"       {req.summary}\n       {req.options}", flush=True)
                    pending[ev.request_id] = a.decision or input("    decision > ")
            elif ev.type in ("failed", "error"):
                print(f"{t}  ✗ {ev.data}", flush=True)
        if not pending:
            break
        stream = wf.run(stream=True, responses=pending)
    print(f"done in {time.time() - started:.1f}s")


if __name__ == "__main__":
    asyncio.run(main())
