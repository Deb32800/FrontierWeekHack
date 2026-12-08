"""NearMiss as a code-based workflow (Microsoft Agent Framework) over the six Foundry agents.

Foundry's visual workflows were retired on 1 December 2026; this is the code-first replacement Microsoft recommends.
Each agent node is the real Foundry agent of the same name, called through FoundryAgent. Two nodes pause for a person:
the worker (when the equipment is unclear) and the Safety Manager (before any stop-work or escalation is acted on).

    router ─┬─ report ─▶ intake ─┬─ unclear ─▶ ask_worker ─▶ intake
            │                    └─ clear ───▶ pattern ─┬─ ESCALATE / ACT NOW ─▶ precedent ─▶ brief
            │                                           └─ WATCH / LOG ────────────────────▶ brief
            │                                    brief ─┬─ needs a decision ─▶ safety_manager ─▶ recorder
            │                                           └─ no decision ──────▶ done
            ├─ REPLAY <case> ─▶ replay
            └─ STATUS / decision ─▶ recorder
"""
import asyncio
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import requests
from agent_framework import Case, Default, Executor, WorkflowBuilder, WorkflowContext, handler, response_handler
from agent_framework.foundry import FoundryAgent
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv
from typing_extensions import Never

ROOT = Path(__file__).parent.parent
load_dotenv(ROOT / ".env")
REPORT_ID = re.compile(r"\bNM-\d{4}\b")
MANAGER = "Safety Manager (Maria Okafor)"


# ------------------------------------------------------------------ messages between the nodes

@dataclass
class Report:
    text: str
    answer: str = ""


@dataclass
class IntakeResult:
    text: str
    facts: dict
    question: str = ""


@dataclass
class Filed:
    report_id: str
    verdict: str
    score: int
    summary: str
    approval_required: bool
    pattern_text: str


@dataclass
class Precedent:
    filed: Filed
    text: str


@dataclass
class Brief:
    filed: Filed
    text: str


@dataclass
class WorkerQuestion:
    question: str
    report: str


@dataclass
class ApprovalRequest:
    report_id: str
    verdict: str
    score: int
    summary: str
    brief: str
    options: str = "Reply APPROVE, DOWNGRADE <reason> or CLOSE <action taken>, or LATER to leave it open."


@dataclass
class Command:
    text: str
    report_id: str = ""
    decided_by: str = MANAGER


@dataclass
class ReplayRequest:
    case: str


# ------------------------------------------------------------------ helpers

_agents: dict = {}


def agent(name):
    if name not in _agents:
        local = os.getenv("NEARMISS_HOSTED") != "1"
        _agents[name] = FoundryAgent(project_endpoint=os.environ["PROJECT_ENDPOINT"], agent_name=name,
                                     credential=DefaultAzureCredential(exclude_managed_identity_credential=local),
                                     allow_preview=True, timeout=90)
    return _agents[name]


async def ask(name, text, attempts=2):
    """Runs one Foundry agent (streaming, which completes reliably) and returns its text."""
    last = None
    for _ in range(attempts):
        try:
            async def go():
                stream = agent(name).run(text, stream=True)
                async for _ in stream:
                    pass
                return (await stream.get_final_response()).text
            return await asyncio.wait_for(go(), timeout=90)
        except Exception as e:
            last = e
    raise RuntimeError(f"{name} did not answer: {last}")


def engine(path):
    r = requests.get(os.environ["NEARMISS_API_URL"].rstrip("/") + path,
                     headers={"x-functions-key": os.environ["NEARMISS_API_KEY"]}, timeout=30)
    r.raise_for_status()
    return r.json()


def parse_json(text):
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start:end + 1])


def readable(brief):
    """The Brief agent answers in JSON sections; turn them into a short readable brief."""
    try:
        b = parse_json(brief)
    except ValueError:
        return brief
    out = [b.get("headline", "")]
    if b.get("translation"):
        out.append(f"Translation: {b['translation']}")
    p = b.get("precedent") or {}
    if p:
        out.append(f"\nThis has happened before: {p.get('case')} ({p.get('deaths')}). {p.get('match')} Lesson: {p.get('lesson')}")
    if b.get("action"):
        out.append(f"\nAction now: {b['action']}")
    out += [f"- {r}" for r in b.get("rules", [])]
    if b.get("notice"):
        out.append("\nNotice to send:\n" + b["notice"])
    if b.get("memory"):
        out.append("\nFrom memory:\n" + "\n".join(f"- {m}" for m in b["memory"]))
    return "\n".join(x for x in out if x)


def pattern_facts(text, report_id):
    """Verdict, score and approval from the Pattern agent's own answer (falls back to the engine API if needed)."""
    v = re.search(r"Verdict:\s*\**\s*(ACT NOW|ESCALATE|WATCH|LOG)\**\s*\(score\s*(\d+)\)", text)
    a = re.search(r"Approval needed:\**\s*(YES|NO)", text)
    summary = re.search(r"\*\*Pattern:\*\*\s*(.+)", text)
    if v and a:
        return v.group(1), int(v.group(2)), a.group(1) == "YES", summary.group(1).strip() if summary else ""
    facts = engine(f"/reports/{report_id}")
    return (facts["risk"]["verdict"], facts["risk"]["score"], facts["action"]["approval_required"], facts["pattern"]["summary"])


# ------------------------------------------------------------------ nodes

class Router(Executor):
    """Start node: decides which path a message takes."""

    @handler
    async def route(self, message: str, ctx: WorkflowContext[Report | ReplayRequest | Command]) -> None:
        text = " ".join(str(message).split())
        head = text.split(" ", 1)[0].upper()
        if head == "REPLAY":
            await ctx.send_message(ReplayRequest(case=text[6:].strip() or "itaewon"))
        elif head == "STATUS":
            await ctx.send_message(Command(text="STATUS"))
        elif head in ("APPROVE", "DOWNGRADE", "CLOSE"):
            found = REPORT_ID.search(text)
            await ctx.send_message(Command(text=text, report_id=found.group(0) if found else ""))
        else:
            await ctx.send_message(Report(text=text))


class Intake(Executor):
    """Foundry agent nearmiss-intake: the worker's words to exact facts (equipment, hazard, three yes/no facts)."""

    @handler
    async def run(self, report: Report, ctx: WorkflowContext[IntakeResult]) -> None:
        prompt = report.text if not report.answer else f"{report.text}\n\nAnswer to your question: {report.answer}"
        facts = parse_json(await ask("nearmiss-intake", prompt))
        facts["text"] = report.text
        question = (facts.get("question") or "").strip() if not str(facts.get("asset_id") or "").strip() else ""
        await ctx.send_message(IntakeResult(text=report.text, facts=facts, question=question))


class AskWorker(Executor):
    """Human in the loop: the worker answers one question when the equipment is unclear."""

    def __init__(self, id, hosted=False):
        super().__init__(id=id)
        self.hosted = hosted

    @handler
    async def ask_worker(self, result: IntakeResult, ctx: WorkflowContext[Report, str]) -> None:
        if self.hosted:
            await ctx.yield_output(f"One question before I file this: {result.question}\n"
                                   "Please send the report again with that detail.")
            return
        await ctx.request_info(request_data=WorkerQuestion(question=result.question, report=result.text), response_type=str)

    @response_handler
    async def on_answer(self, original: WorkerQuestion, answer: str, ctx: WorkflowContext[Report, str]) -> None:
        await ctx.send_message(Report(text=original.report, answer=answer))


class Pattern(Executor):
    """Foundry agent nearmiss-pattern: files the report; the engine links earlier reports and scores it with fixed rules."""

    @handler
    async def run(self, result: IntakeResult, ctx: WorkflowContext[Filed]) -> None:
        text = await ask("nearmiss-pattern", json.dumps(result.facts))
        found = REPORT_ID.search(text)
        if not found:
            raise RuntimeError("the Pattern agent did not file the report: " + text[:200])
        verdict, score, approval, summary = pattern_facts(text, found.group(0))
        await ctx.send_message(Filed(report_id=found.group(0), verdict=verdict, score=score, summary=summary,
                                     approval_required=approval, pattern_text=text))


class PrecedentSearch(Executor):
    """Foundry agent nearmiss-precedent: site rules and a real disaster with the same warning signs (File Search)."""

    @handler
    async def run(self, filed: Filed, ctx: WorkflowContext[Precedent]) -> None:
        await ctx.send_message(Precedent(filed=filed, text=await ask("nearmiss-precedent", filed.pattern_text)))


class BriefWriter(Executor):
    """Foundry agent nearmiss-brief: the Safety Manager's decision brief, using Foundry memory of past decisions."""

    async def _write(self, filed: Filed, precedent: str, ctx):
        text = await ask("nearmiss-brief", f"Report id: {filed.report_id}\n\nPattern agent result:\n{filed.pattern_text}\n\n"
                                           f"Precedent agent result:\n{precedent}")
        await ctx.send_message(Brief(filed=filed, text=text))

    @handler
    async def from_precedent(self, found: Precedent, ctx: WorkflowContext[Brief]) -> None:
        await self._write(found.filed, found.text, ctx)

    @handler
    async def from_pattern(self, filed: Filed, ctx: WorkflowContext[Brief]) -> None:
        await self._write(filed, "No precedent search needed for this verdict.", ctx)


class SafetyManager(Executor):
    """Human in the loop: nothing is stopped, downgraded or closed until a named person decides."""

    def __init__(self, id, hosted=False):
        super().__init__(id=id)
        self.hosted = hosted

    @handler
    async def request_decision(self, brief: Brief, ctx: WorkflowContext[Command, str]) -> None:
        f = brief.filed
        head = f"{f.verdict} on {f.report_id} (score {f.score}). {f.summary}\n\n"
        if self.hosted:
            await ctx.yield_output(head + readable(brief.text) + f"\n\nDecision needed from the Safety Manager. Reply APPROVE {f.report_id}, "
                                   f"DOWNGRADE {f.report_id} <reason> or CLOSE {f.report_id} <action taken>. "
                                   "NearMiss never stops or restarts work by itself.")
            return
        await ctx.yield_output(head + readable(brief.text))
        await ctx.request_info(request_data=ApprovalRequest(report_id=f.report_id, verdict=f.verdict, score=f.score,
                                                            summary=f.summary, brief=brief.text), response_type=str)

    @response_handler
    async def on_decision(self, original: ApprovalRequest, decision: str, ctx: WorkflowContext[Command, str]) -> None:
        if not decision.strip() or decision.strip().upper().startswith("LATER"):
            await ctx.yield_output(f"{original.report_id} left open. NearMiss keeps it in STATUS until a person decides.")
            return
        await ctx.send_message(Command(text=decision.strip(), report_id=original.report_id))


class Recorder(Executor):
    """Foundry agent nearmiss-recorder: records the human decision, or lists every warning still open."""

    @handler
    async def run(self, command: Command, ctx: WorkflowContext[Never, str]) -> None:
        if command.text.upper().startswith("STATUS"):
            text = "STATUS"
        else:
            text = f"{command.text}\nReport id: {command.report_id}\nDecided by: {command.decided_by}"
        await ctx.yield_output(await ask("nearmiss-recorder", text))


class Replay(Executor):
    """Foundry agent nearmiss-replay: runs a real disaster's warnings through the same fixed rules."""

    @handler
    async def run(self, request: ReplayRequest, ctx: WorkflowContext[Never, str]) -> None:
        await ctx.yield_output(await ask("nearmiss-replay", f"REPLAY {request.case}"))


class Done(Executor):
    """LOG and WATCH verdicts: no decision needed; the short brief is the result."""

    @handler
    async def finish(self, brief: Brief, ctx: WorkflowContext[Never, str]) -> None:
        f = brief.filed
        await ctx.yield_output(f"{f.verdict} on {f.report_id} (score {f.score}). {f.summary}\n\n" + readable(brief.text))


# ------------------------------------------------------------------ the graph

def build(hosted=False):
    router, intake, ask_worker = Router(id="Router"), Intake(id="Intake agent"), AskWorker(id="Worker answers (human)", hosted=hosted)
    pattern, precedent, brief = Pattern(id="Pattern agent + engine"), PrecedentSearch(id="Precedent agent"), BriefWriter(id="Brief agent")
    manager, recorder = SafetyManager(id="Safety Manager decides (human)", hosted=hosted), Recorder(id="Recorder agent")
    replay, done = Replay(id="Replay agent"), Done(id="Done: no decision needed")
    serious = ("ACT NOW", "ESCALATE")
    return (
        WorkflowBuilder(name="nearmiss-workflow", start_executor=router,
                        description="NearMiss: six Foundry agents, two human decisions, fixed-rule scoring",
                        output_from=[ask_worker, manager, recorder, replay, done])
        .add_switch_case_edge_group(router, [
            Case(condition=lambda m: isinstance(m, ReplayRequest), target=replay),
            Case(condition=lambda m: isinstance(m, Command), target=recorder),
            Default(target=intake),
        ])
        .add_switch_case_edge_group(intake, [
            Case(condition=lambda r: bool(r.question), target=ask_worker),
            Default(target=pattern),
        ])
        .add_edge(ask_worker, intake)
        .add_switch_case_edge_group(pattern, [
            Case(condition=lambda f: f.verdict in serious, target=precedent),
            Default(target=brief),
        ])
        .add_edge(precedent, brief)
        .add_switch_case_edge_group(brief, [
            Case(condition=lambda b: b.filed.approval_required, target=manager),
            Default(target=done),
        ])
        .add_edge(manager, recorder)
        .build()
    )


workflow = build()
