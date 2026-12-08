"""The NearMiss workflow for the Foundry portal: all agents connected in one flow.

Kept for the record. Microsoft retired Foundry workflows on 1 December 2026; since 4 December 2026 this
subscription answers HTTP 410 "workflow_retired". The same agents now run in the same order from code:
api/pipeline.py (website) and orchestrator.py (terminal).
"""
from azure.ai.projects.models import WorkflowAgentDefinition

from agents import WORKFLOW_NAME

ASK = ("Safety Manager, your decision is needed. Reply APPROVE, DOWNGRADE with a reason, or CLOSE with the action taken. "
       "Reply LATER to leave it open.")


def agent(step_id, name, indent, say=None, keep=None):
    pad = " " * indent
    message = f"'=UserMessage(\"{say}\")'" if say else '""'
    out = (f"{pad}- kind: InvokeAzureAgent\n{pad}  id: {step_id}\n{pad}  agent:\n{pad}    name: {name}\n"
           f"{pad}  conversationId: =System.ConversationId\n{pad}  input:\n{pad}    messages: {message}\n"
           f"{pad}  output:\n{pad}    autoSend: true\n")
    if keep:
        out += f"{pad}    messages: {keep}\n"
    return out


def starts(variable, *words):
    tests = [f'StartsWith({variable}, "{w}")' for w in words]
    return "=" + (tests[0] if len(tests) == 1 else f"Or({', '.join(tests)})")


def workflow_yaml(name=WORKFLOW_NAME):
    return (
        "kind: Workflow\n"
        f"name: {name}\n"
        "description: NearMiss - every hazard report is linked to earlier reports, scored, matched to a real precedent, briefed and decided by a human\n"
        "trigger:\n"
        "  kind: OnConversationStart\n"
        "  id: trigger_start\n"
        "  actions:\n"
        "    - kind: SetVariable\n"
        "      id: read_message\n"
        "      variable: Local.Message\n"
        "      value: =Upper(System.LastMessageText)\n"
        "    - kind: ConditionGroup\n"
        "      id: route_by_message\n"
        "      conditions:\n"
        f"        - condition: {starts('Local.Message', 'REPLAY')}\n"
        "          id: replay_branch\n"
        "          actions:\n"
        + agent("replay_real_case", "nearmiss-replay", 12) +
        f"        - condition: {starts('Local.Message', 'STATUS')}\n"
        "          id: status_branch\n"
        "          actions:\n"
        + agent("list_open_warnings", "nearmiss-recorder", 12) +
        f"        - condition: {starts('Local.Message', 'APPROVE', 'DOWNGRADE', 'CLOSE')}\n"
        "          id: decision_branch\n"
        "          actions:\n"
        + agent("record_decision_direct", "nearmiss-recorder", 12) +
        "      elseActions:\n"
        + agent("step_1_intake", "nearmiss-intake", 8)
        + agent("step_2_pattern", "nearmiss-pattern", 8,
                say="Pattern agent: file the Intake result above and report what the engine found.", keep="Local.PatternMessages")
        + "        - kind: SetVariable\n"
          "          id: keep_verdict\n"
          "          variable: Local.PatternText\n"
          "          value: =MessageText(Local.PatternMessages)\n"
          "        - kind: ConditionGroup\n"
          "          id: needs_human_decision\n"
          "          conditions:\n"
          '            - condition: =Or(!IsBlank(Find("Verdict: ACT NOW", Local.PatternText)), !IsBlank(Find("Verdict: ESCALATE", Local.PatternText)))\n'
          "              id: escalate_branch\n"
          "              actions:\n"
        + agent("step_3_precedent", "nearmiss-precedent", 16,
                say="Precedent agent: find the site rules that apply and one real past case with the same warning signs.")
        + agent("step_4_brief", "nearmiss-brief", 16, say="Brief agent: write the decision brief for the report filed above.")
        + "                - kind: Question\n"
          "                  id: human_decision\n"
          "                  variable: Local.Decision\n"
          "                  entity: StringPrebuiltEntity\n"
          "                  skipQuestionMode: SkipOnFirstExecutionIfVariableHasValue\n"
          f'                  prompt: "{ASK}"\n'
          "                - kind: ConditionGroup\n"
          "                  id: decision_given\n"
          "                  conditions:\n"
          f"                    - condition: {starts('Upper(Local.Decision)', 'APPROVE', 'DOWNGRADE', 'CLOSE')}\n"
          "                      id: decided_branch\n"
          "                      actions:\n"
        + agent("step_5_recorder", "nearmiss-recorder", 24)
        + "                  elseActions:\n"
          "                    - kind: SendActivity\n"
          "                      id: left_open\n"
          '                      activity: "Left open. NearMiss keeps this warning in STATUS until a human closes it."\n'
          "          elseActions:\n"
        + agent("step_3_short_note", "nearmiss-brief", 12, say="Brief agent: write the short note for the report filed above.")
        + "    - kind: EndConversation\n"
          "      id: step_end\n"
    )


def ensure_workflow(f):
    version = f.create_version(WORKFLOW_NAME, WorkflowAgentDefinition(workflow=workflow_yaml()),
                               "NearMiss: all agents connected in one flow, with a human decision step")
    print(f"workflow: {WORKFLOW_NAME} v{version}")
    return version


if __name__ == "__main__":
    print(workflow_yaml())
