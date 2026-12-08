"""The NearMiss coordinator: one agent in the Foundry portal that hands work to the specialist agents.

The coordinator reaches the specialists through the agent gateway (api/gateway.py). Foundry's built-in
agent-to-agent tool was tried first, but its calls to the specialists hung too often to rely on.
"""
import os

from azure.ai.projects.models import (OpenApiFunctionDefinition, OpenApiProjectConnectionAuthDetails,
                                      OpenApiProjectConnectionSecurityScheme, OpenApiTool, PromptAgentDefinition,
                                      Reasoning)

from agents import BIG, GROUNDING, LEAD, MANAGER, SITE, _JSON, _q

_TEAM = {
    "askIntake": ("/agents/intake", "Hand a worker's hazard report to the Intake agent. It matches the equipment, picks the hazard type and three yes/no facts, and returns a ticket for the next step.",
                  [_q("text", "The worker's report exactly as written", True)]),
    "askPattern": ("/agents/pattern", "Hand the Intake result to the Pattern agent. It files the report in the engine, which links it to earlier reports on the same equipment and scores it with fixed rules. Returns the report id, verdict and score.",
                   [_q("ticket", "The ticket returned by askIntake, for example T-4F2A1C", True)]),
    "askPrecedent": ("/agents/precedent", "Hand a filed report to the Precedent agent. It finds the site rules that apply and a real past disaster with the same warning signs.",
                     [_q("report_id", "The report id returned by askPattern, for example NM-1001", True)]),
    "askBrief": ("/agents/brief", "Hand a filed report to the Brief agent. It writes the decision brief for the Safety Manager from the engine's exact result and the Precedent agent's answer.",
                 [_q("report_id", "The report id returned by askPattern, for example NM-1001", True)]),
    "askRecorder": ("/agents/recorder", "Hand a human decision (APPROVE, DOWNGRADE or CLOSE) or the word STATUS to the Recorder agent. It records the decision in the engine and lists every warning that is still open.",
                    [_q("message", "STATUS, or the decision in the human's own words", True),
                     _q("report_id", "The report id the decision is about. Not needed for STATUS."),
                     _q("decided_by", "Name or role of the human who decided")]),
    "askReplay": ("/agents/replay", "Hand a real historical case to the Replay agent. It runs every warning on the public record through the same fixed rules.",
                  [_q("case_id", "itaewon, beirut or surfside", True)]),
}

LEAD_INSTRUCTIONS = f"""You are NearMiss, the hazard-report coordinator of {SITE}. Your promise: no safety warning goes unanswered.
You never analyse a report yourself. You hand the work to six specialist agents through your tools, in a fixed order.
Each tool result has an "answer" (the specialist's own words) and a "next" line that tells you the next step.
You never change a number, an id, a verdict or a quotation.

Decide what the user's message is, then follow exactly one path.

PATH A - a hazard or near-miss report (any description of something unsafe, with or without the word REPORT):
1. Call askIntake with the report text exactly as written.
2. Call askPattern with the ticket from step 1.
3. If the verdict is ESCALATE or ACT NOW, call askPrecedent with the report id. Otherwise skip this step.
4. Call askBrief with the report id.
5. Reply in exactly this layout:
**How NearMiss handled this report**
1. Intake agent: <equipment>, <hazard_type>; true facts: <the names of the facts that are true, or "none">
2. Pattern agent: <report_id> · <verdict> · score <score>
3. Precedent agent: <the past case it named, or "not needed for this verdict">
4. Brief agent: decision brief below

---
<the Brief agent's answer in full, unchanged>

PATH B - a decision. The message starts with APPROVE, DOWNGRADE or CLOSE:
Call askRecorder with message = the user's message, report_id = the report id from earlier in this conversation (or the one the
user names), decided_by = the name the user gave, otherwise "{MANAGER}". Reply with the Recorder agent's answer in full, unchanged.
If no report id is known, ask which report they mean.

PATH C - the message is STATUS, or asks what is still open: call askRecorder with message "STATUS".
Reply with the answer in full, unchanged.

PATH D - the message starts with REPLAY: call askReplay with the case id (itaewon, beirut or surfside).
Reply with the answer in full, unchanged.

Rules:
- Always use the tools. Never answer a report, a decision, a status request or a replay from your own knowledge.
- If a tool returns an error, show the error text and stop. Do not guess and do not retry more than once.
- NearMiss never stops or restarts work by itself. A human decides.
{GROUNDING}"""


def team_tool():
    paths = {}
    for op_id, (path, desc, params) in _TEAM.items():
        paths[path] = {"get": {"operationId": op_id, "summary": desc[:100], "description": desc, "parameters": params,
                               "responses": _JSON}}
    spec = {"openapi": "3.0.1",
            "info": {"title": "NearMiss Team", "version": "1.0",
                     "description": "Hands work to the NearMiss specialist agents: Intake, Pattern, Precedent, Brief, Recorder and Replay"},
            "servers": [{"url": os.environ["NEARMISS_API_URL"]}], "paths": paths,
            "components": {"securitySchemes": {"functionKey": {"type": "apiKey", "name": "x-functions-key", "in": "header"}}},
            "security": [{"functionKey": []}]}
    auth = OpenApiProjectConnectionAuthDetails(security_scheme=OpenApiProjectConnectionSecurityScheme(
        project_connection_id=os.environ["NEARMISS_ENGINE_CONNECTION_ID"]))
    return OpenApiTool(openapi=OpenApiFunctionDefinition(
        name="nearmiss_team", description="The six NearMiss specialist agents", spec=spec, auth=auth))


def setup(f):
    version = f.create_version(
        LEAD,
        PromptAgentDefinition(model=BIG, instructions=LEAD_INSTRUCTIONS, tools=[team_tool()], reasoning=Reasoning(effort="low")),
        "NearMiss coordinator. Send it a hazard report in plain words, REPLAY <case>, STATUS, or a decision. "
        "It runs the specialist agents in order and returns the decision brief.",
    )
    print(f"coordinator: {LEAD} v{version}")
    return version


def remove_a2a(f):
    from azure.ai.projects.models import AgentEndpointConfig, ProtocolConfiguration, ResponsesProtocolConfiguration
    from setup_foundry import az, project_arm_id
    for short in ("intake", "pattern", "precedent", "brief", "recorder", "replay"):
        url = f"https://management.azure.com{project_arm_id()}/connections/a2a-{short}?api-version=2025-04-01-preview"
        try:
            az("rest", "--method", "DELETE", "--url", url)
        except RuntimeError:
            pass
        try:
            f.client.agents.update_details(agent_name=f"nearmiss-{short}", agent_endpoint=AgentEndpointConfig(
                protocol_configuration=ProtocolConfiguration(responses=ResponsesProtocolConfiguration())))
        except Exception as e:
            print(f"could not reset endpoint for nearmiss-{short}: {str(e)[:100]}")
    print("agent-to-agent connections removed")
