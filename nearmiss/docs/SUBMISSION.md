# Submission text (draft)

This is a draft. The rules require your own work and your own words, so rewrite it as you would explain it, and change
anything that isn't true for you. The rules ask for:
- the problem;
- the expected impact;
- how it was built with Microsoft Foundry;
- purpose and audience;
- a build and refinement summary;
- screenshots or example interactions;
- lessons learned.

---

## NearMiss: no safety warning goes unanswered

**The problem.** The ILO estimates 2.93 million people die from work every year, and 395 million more are injured. Before the
worst accidents, someone usually warned. In Seoul in 2022, eleven emergency calls about the same alley came in over four
hours before the Itaewon crush; each was handled alone. In Beirut, customs officials wrote at least six letters about the
ammonium nitrate before it exploded in 2020. Workplaces collect thousands of hazard reports, but nobody joins them up,
nobody owns them, and workers stop reporting when nothing happens.

**Who it's for.** Workers on any industrial site, port, plant or construction site, and the safety managers who must act on
what they report.

**What it does.**
- **For the worker:** they report a hazard in seconds by voice, photo or text, in their own language, without needing to
  know the equipment number. If something is unclear, NearMiss asks one question. The worker is told straight away whether
  this is a repeat and who has been alerted. Later they see what was done.
- **For the manager:** they see every open warning, most urgent first, with:
  - the earlier reports about the same equipment;
  - a score built from fixed rules;
  - a real disaster with the same warning signs.

  They approve a stop-work, downgrade it with a reason, or close it with the fix, under their own name.

**How it's built with Microsoft Foundry.**
- **Six Foundry agents, each with one job and only its own tools:**
  - The Intake agent reads speech, text and photos.
  - The Pattern agent files the report in an exact engine through an OpenAPI tool.
  - The Precedent agent searches a knowledge base of public investigation summaries and the site rules with File Search.
  - The Brief agent writes the manager's decision brief using Foundry memory of past decisions and standing instructions.
  - The Recorder agent records decisions.
  - The Replay agent runs real disasters through the same rules.
- **The engine is code, not AI:** it links reports and scores them, so the same report always gets the same answer.
- **Hosting:** the website and engine run on Azure Functions and call Foundry with a managed identity.
- **Voice:** Azure AI Speech, with language detection and a multilingual neural voice.
- **Quality:** every run is traced in Application Insights, and quality is measured with Foundry evaluations.
- **Safety:**
  - A person makes every stop-work decision.
  - Prompt Shields and code checks stop anyone talking the AI out of a risk.

**Expected impact.** Repeated warnings become visible the moment the second one arrives, with an owner and a deadline. In
replays of real public records, NearMiss's rules would have demanded action:
- at Itaewon: at call 3, 1 hour 42 minutes before the crush;
- at Beirut: at the third warning, in December 2014, more than five years before the explosion.

These replays show when the warnings would have been joined up and forced to a decision-maker. They do not prove the
disasters would have been prevented.

**Build and refinement.**
- **First design:** one coordinator agent calling the others. It stalled whenever a tool call took more than a few seconds,
  so I moved the orchestration into code.
- **Foundry workflow:** I then built it as a Foundry visual workflow. Microsoft retired those on 1 December 2026, so I
  rebuilt the flow as a code-based workflow in Microsoft Agent Framework. It connects the six Foundry agents with
  conditional routing and two human-in-the-loop pauses, and is shown in DevUI.
- **Evaluation:** 34 test reports, including attempts to trick the AI.
  - **Run 1, 31/34.** The AI treated a missing lock and missing toe boards as "safety device removed" and over-scored them.
  - **Run 2, 30/34.** Prompt Shields blocked one trick report, which would have lost a real gas leak, so I added a fallback
    that strips the instruction and files the hazard anyway. This run also showed the yes/no judgements varying between
    runs, and one of my own expected answers was inconsistent.
  - **Run 3, 33/34.** I tightened the definitions and fixed my test answer.
  - **Run 4, 33/34**, with equipment 34/34. The equipment lookup now returns both options when a tag number and a name
    disagree, so the agent decides from the meaning.

**Example interaction.**
- Worker (voice): "Night shift. Strong gas smell near the condensate pump again. The safety valve is still off for testing,
  and the day shift didn't know."
- NearMiss: "Which condensate pump: A (P-101) or B (P-102)?" Worker: "Pump A."
- NearMiss: "Report NM-1001 received. This is serious: work on P-101 must stop now and be made safe. This is report number 3
  about P-101, so it is now a pattern, not a one-off. The Unit 100 shift supervisor and the Safety Manager have been
  alerted. Thank you for reporting it."
- The manager's brief names Piper Alpha 1988 as the precedent (a safety valve removed and the next shift not told).
  The Safety Manager approves the stop-work.

**Lessons learned.**
- Keep numbers and verdicts in code. Let the AI read, ask and explain.
- Evaluation found problems I would not have seen by trying it myself, including a mistake in my own test answers.
- Security has to assume someone will try to talk the system out of a risk.
- The hardest part was not the agents. It was deciding what counts as "the same equipment" and "a safety device missing".

**Honest limits.**
- The plant and its report history are invented; the disasters, warnings and investigations are real and sourced.
- Manager sign-in uses personal codes because my university directory does not allow the app registration that Microsoft
  Entra sign-in needs.

**Sources and credits.**
- Opening footage: BBC News, "South Korea crush: Police admit inadequate response" (1 November 2022),
  https://youtu.be/eSlbObER_Fo, including crowd video by @seoul_4k.
- Itaewon calls: police emergency (112) call transcripts released on 1 November 2022, as reported by BBC News.
- Other disasters: the public investigation reports listed in `kb/`.

## Screenshots to take

1. Worker phone: the follow-up question, then the red ACT NOW card.
2. Manager desk: the open report with pattern, score bars and brief.
3. Manager desk: the Itaewon replay timeline.
4. Foundry: Agents list with the six NearMiss agents.
5. Foundry: Evaluations, `nearmiss-report-accuracy`.
6. Foundry: a trace of one report.
7. The red "tried to instruct the AI" box.
