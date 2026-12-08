# NearMiss workflow (code-based, Microsoft Agent Framework)

Microsoft retired Foundry's visual workflows on 1 December 2026, and recommends code-based workflows built with Microsoft
Agent Framework. This folder is that workflow. Every agent node calls the real Foundry agent of the same name
(`nearmiss-intake`, `nearmiss-pattern`, ...) through `FoundryAgent`, so every run also appears in Foundry's traces.

![NearMiss workflow](nearmiss_workflow.png)

- **Router** sends a report to Intake, `REPLAY <case>` to Replay, and `STATUS` or a decision to Recorder.
- **Intake agent** turns the worker's words into facts. If the equipment is unclear, the workflow pauses for the
  **worker** to answer one question, then runs Intake again.
- **Pattern agent + engine** files the report. The engine links earlier reports and scores them with fixed rules.
- **Precedent agent** runs only for ESCALATE and ACT NOW. It finds the site rules and a real disaster with the same signs.
- **Brief agent** prepares the decision, using Foundry memory.
- **Safety Manager decides** is a pause for a person. Nothing is stopped, downgraded or closed until they answer.
  Then **Recorder agent** records it.
- **Done**: LOG and WATCH reports need no decision.

## Set up (once)

```bash
/opt/anaconda3/bin/python3.12 -m venv ~/.venvs/nearmiss-af
~/.venvs/nearmiss-af/bin/pip install --pre -r af_workflow/requirements.txt
```

It reads `../.env` and signs in with your Azure CLI login (`az login`).

## Show it

```bash
~/.venvs/nearmiss-af/bin/python af_workflow/devui.py          # opens the graph in the browser (http://localhost:8090)
```

DevUI draws the graph, and **Configure & Run** runs it with live events and traces.

## Run it in the terminal

```bash
~/.venvs/nearmiss-af/bin/python af_workflow/run.py "Night shift. Strong gas smell near the condensate pump again. The safety valve is still off for testing, and the day shift didn't know." --answer "Pump A." --decision "APPROVE"
~/.venvs/nearmiss-af/bin/python af_workflow/run.py "REPLAY itaewon"
~/.venvs/nearmiss-af/bin/python af_workflow/run.py "STATUS"
```

Leave out `--answer` and `--decision` to type them when the workflow pauses. A full report run takes about a minute and
makes about seven agent calls. Run `./demo_prep.sh` afterwards to reset the demo data.

## Diagram

```bash
~/.venvs/nearmiss-af/bin/python af_workflow/diagram.py    # nearmiss_workflow.mmd / .svg / .png, from WorkflowViz
```

Tested on 5 December 2026: a full report run finished in 54 seconds. It asked "Which condensate pump?", got "Pump A",
scored ACT NOW (145), matched Piper Alpha, waited for approval and recorded it. Replay of Surfside took 6 seconds.
