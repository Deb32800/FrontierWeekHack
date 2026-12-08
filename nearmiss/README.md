# NearMiss: no safety warning goes unanswered

Almost every workplace disaster was reported before it happened. The reports were not joined up, and nobody owned them.
NearMiss lets a worker report a hazard in seconds, by voice, photo or text, in any language. Six agents on Microsoft
Foundry link the report to every earlier warning about the same equipment, score it with fixed rules, find a real
disaster with the same warning signs, and put a decision in front of a named manager. A person always decides.

Built for the Microsoft Agent-a-thon, Level 3 Architect track (Microsoft Foundry).

Solution design document: [PDF](docs/solution/NearMiss_Solution_Design.pdf) · [Word](docs/solution/NearMiss_Solution_Design.docx)

## What it looks like

| Worker (phone) | Manager (laptop) |
|---|---|
| Taps the microphone and speaks, types, or sends a photo. Any of English, Hindi, Japanese or Spanish by voice; any language by text | Signs in with a personal code |
| If the equipment is unclear, NearMiss asks one question ("Which pump: A or B?") | Sees live warnings, most urgent first, new ones flash in |
| Hears and reads the result in their own language: "Report NM-1001 received. This is serious: work on P-101 must stop now. This is report number 3 about P-101." | Opens a warning: the worker's words and photo, the earlier reports, the score line by line, and the decision brief with a real precedent |
| "My reports" shows what happened to each report, for example "FIXED: valve refitted and tested" | Approves stop-work, downgrades with a reason, or closes with the fix. The name comes from the sign-in |
| | Replays real disasters (Itaewon 2022, Beirut 2020, Surfside 2021) through the same rules |

## How it works

```
 Worker phone                                   Manager desk
 voice · photo · text, any language            sign-in · live warnings · decisions · replays
        │                                                   │
        └──────── NearMiss website + engine (Azure Functions, Python) ───────┘
                 │ runs the agents (managed identity)        ▲ agents call the engine through
                 ▼                                           │ OpenAPI tools (key held in a Foundry connection)
  Microsoft Foundry project
   1 Intake     reads words and photo, finds the equipment, asks one question if unclear   tool: resolveAsset
   2 Pattern    files the report; the engine links earlier reports and scores it            tool: fileReport
   3 Precedent  finds the site rules and a real disaster with the same signs               tool: File Search
   4 Brief      writes the manager's decision brief, using memory of past decisions         tools: getReport, Memory
   5 Recorder   records decisions and lists open warnings (terminal and chat use)           tools: recordDecision, getOpenWarnings
   6 Replay     replays a real disaster through the rules                                   tools: getReplay, listReplays
  Knowledge: 7 public investigation summaries + the plant's safety rules · Memory store · Evaluations · Traces
```

The AI never sets a score. It reads and writes; the engine counts and scores with fixed rules, so the same report always
gets the same verdict:

- **LOG**: below 25 points. Recorded.
- **WATCH**: 25 points or more. The area supervisor fixes it within 7 days.
- **ESCALATE**: 50 points or more. The Safety Manager decides within 24 hours.
- **ACT NOW**: 90 points or more. Stop work. Only the Safety Manager can approve a restart.

The rules are in [engine.py](engine.py) and written out for people in [kb/eastport_safety_rules.md](kb/eastport_safety_rules.md).

Foundry's visual workflows were retired by Microsoft on 1 December 2026. The whole multi-agent flow is now a code-based
workflow in Microsoft Agent Framework, Microsoft's recommended replacement: [af_workflow/](af_workflow/). It connects the six
Foundry agents with conditional routing and two pauses for people, and DevUI draws the graph and runs it. The website runs
the same agents in the same order ([api/pipeline.py](api/pipeline.py)). [workflow.py](workflow.py) keeps the retired portal
workflow's definition for reference.

## Security

- **Scores come from code, not from the AI.** The engine also reads the worker's own words and can only raise a risk:
  gas, fire or overpressure, a removed or bypassed safety device, or a shift that was not told.
- **Attempts to instruct the AI are caught twice.** Microsoft Foundry's Prompt Shields block them. When they do, NearMiss
  removes the instruction sentence in code, still files the real hazard, and shows the manager a red warning.
- **Each agent can only touch its own part of the engine.** The Intake agent can only look up equipment; only the
  Recorder can write decisions.
- **No keys in prompts or in the browser.**
  - The engine key is held in a Foundry connection.
  - The website calls Foundry with a managed identity.
  - The browser gets 10-minute voice tokens.
- **Workers:**
  - They open NearMiss with a site code (the QR poster) and need no name.
  - Each report returns a private receipt, so a phone can only see its own reports.
  - Requests are limited per hour, so strangers cannot burn credits.
- **Managers:**
  - Each manager has a personal code, stored only as a hash.
  - Sessions are signed and last 8 hours, and 5 wrong codes lock sign-in for 15 minutes.
  - The decision name always comes from the session.
- **Web safety:**
  - A strict content security policy and no framing.
  - AI-written text is sanitised before it is shown.
- **Honest gap:** Microsoft Entra sign-in needs an app registration, which this university directory does not allow.
  In production, the manager codes would be replaced by Entra ID.

## Results

- **Evaluation:** 34 test reports, run on the Intake agent with the engine's verdict checked against the expected answer.
  - The set is 30 normal reports plus 4 that try to trick the AI.
  - Final run: verdict 33/34, equipment 34/34, yes/no facts 34/34. The one miss under-scored a leaning pallet stack.
  - Earlier runs scored 31/34 and 30/34. Each fix is described in [docs/SUBMISSION.md](docs/SUBMISSION.md).
  - Every run is logged in Foundry under Evaluations, as `nearmiss-report-accuracy`.
- **Replays of real warnings:**
  - Itaewon 2022: ACT NOW at call 3 of 11, 1 h 42 min before the crush.
  - Beirut 2020: ACT NOW at the third written warning, December 2014, 5 years 8 months before.
  - Surfside 2021: ESCALATE at the April 2021 letter, 76 days before. It never reaches ACT NOW, and the replay says so.
- **Speed:** about 5 seconds to understand a report, 6 seconds to file and score it, and 13 seconds for the manager's brief.
- **Tests:** 23 unit tests for the engine ([tests/test_engine.py](tests/test_engine.py)).

## Honest limits

- The plant (Norvale Industries, Eastport Plant), its equipment and its 90-day report history are invented. The disasters, the
  warnings before them, and the precedent documents are real and sourced.
- The AI can still misread a report. The engine's checks only ever raise a risk, and every ACT NOW and ESCALATE goes to a person.
- A replay shows when repeated warnings would have been joined up and put in front of a decision-maker. It does not prove
  the disaster would have been prevented.

## Run it

```bash
python3.12 -m venv ~/.venvs/nearmiss && ln -sfn ~/.venvs/nearmiss .venv
.venv/bin/pip install -r requirements.txt
az login
bash infra/deploy.sh                 # resource group, Foundry project, models, App Insights -> .env
bash infra/deploy_api.sh             # engine + website on Azure Functions, codes and keys
.venv/bin/python setup_foundry.py --reseed   # engine connection, knowledge base, memory, 6 agents
./demo_prep.sh                       # before every recording or tester session
```

Everyday commands:

```bash
.venv/bin/python orchestrator.py report "Gas smell at pump P-101 again"    # the full pipeline in the terminal
.venv/bin/python orchestrator.py replay itaewon
.venv/bin/python orchestrator.py status
.venv/bin/python orchestrator.py memory                                     # what Foundry memory holds
.venv/bin/python orchestrator.py reset                                      # remove everything filed through NearMiss
.venv/bin/python infra/configure_app.py add "Your Name" "Safety Manager"    # new manager code, then:
.venv/bin/python infra/configure_app.py                                     # push it to the website
.venv/bin/python eval/run_eval.py                                           # evaluation, logged to Foundry
.venv/bin/python tests/test_engine.py
```

Links and codes are in `private/links.txt` and `.secrets.json` (both kept out of git). A printable QR poster for the
worker link is `private/site_poster.html`.

After the contest, delete everything with `az group delete -n nearmiss-rg-<suffix>`.

## Files

| Path | What it is |
|---|---|
| [engine.py](engine.py) | Equipment matching, pattern linking, fixed-rule scoring, safety checks, decisions, replays |
| [agents.py](agents.py) | The six Foundry agents: instructions, tools, models |
| [af_workflow/](af_workflow/) | The multi-agent workflow in Microsoft Agent Framework, with DevUI and a diagram |
| [api/](api/) | Azure Functions app: engine API, website routes, sign-in and limits ([access.py](api/access.py)), agent pipeline ([pipeline.py](api/pipeline.py)) |
| [api/web/](api/web/) | Worker page and manager page |
| [data/](data/) | The invented plant and its history ([build_data.py](data/build_data.py)), and the three real replays |
| [kb/](kb/) | Knowledge base: plant safety rules and seven real investigation summaries |
| [eval/](eval/) | 34-case evaluation set, runner and latest results |
| [setup_foundry.py](setup_foundry.py), [infra/](infra/) | Azure and Foundry setup |
| [docs/](docs/) | Demo guide, video script, submission text, tester guide |
