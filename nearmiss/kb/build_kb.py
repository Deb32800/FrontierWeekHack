import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
import engine  # noqa: E402

R = engine.RULES
S = engine.SITE


def main():
    hazards = "\n".join(f"| {h['label']} | {h['potential']} |" for h in engine.HAZARDS.values())
    areas = "\n".join(f"| {a['name']} | {a['supervisor']} |" for a in S["areas"].values())
    doc = f"""# {S['company']} {S['site']}: Safety Rules and Near-Miss Procedure (NM-PRO-01)

Owner: Safety Manager, {S['safety_manager']}. Applies to all employees and contractors on all shifts.

## Part 1. Life-saving rules

- **Rule 1. Stop-work authority.** Any person may stop any job they believe is unsafe. Nobody may be blamed for stopping work.
- **Rule 2. Report every hazard and near miss.** Report it in your own words on the same shift. You do not need to know the equipment tag.
- **Rule 3. Removed safety devices.** Equipment with a safety device removed (relief valve, safety valve, trip, alarm, gas detector, guard, high-level switch) must be isolated and locked so it cannot be started. The removal must be written on the shift handover log, and the permit must hang at the equipment.
- **Rule 4. Bypasses.** A safety device may be bypassed or inhibited only with a signed bypass form. The form is valid for one shift. An unsigned bypass is treated as a missing safety device.
- **Rule 5. Shift handover.** The outgoing shift tells the incoming shift, in writing, about every open permit, every removed or bypassed safety device and every open hazard report on their unit.
- **Rule 6. Energy isolation.** No work on any equipment without a personal lock. No exceptions.
- **Rule 7. Work at height.** Scaffolds must carry an in-date inspection tag. A scaffold with loose boards, missing toe boards or a loose handrail is out of use until re-inspected.
- **Rule 8. Vehicles and people.** Forklifts stop at every pedestrian crossing. Reversing across a crossing needs a banksman.

## Part 2. How NearMiss scores a report

Every report is linked to earlier reports on the same equipment and scored with fixed rules. The same report always gets the same score.

| Rule | Points |
|---|---|
| Worst credible outcome, potential level 4 | {R['potential_points'][4]} |
| Worst credible outcome, potential level 3 | {R['potential_points'][3]} |
| Worst credible outcome, potential level 2 | {R['potential_points'][2]} |
| Second report on the same equipment within {R['window_days']} days | {R['repeat_points'][2]} |
| Third report | {R['repeat_points'][3]} |
| Fourth or later report | {R['repeat_points'][4]} |
| Reported by two different shifts | {R['shift_points'][2]} |
| Reported by three different shifts | {R['shift_points'][3]} |
| An earlier report on the equipment is still open | {R['open_earlier_points']} |
| The oldest open report is more than {R['overdue_days']} days old | {R['overdue_points']} |
| A safety device is removed, bypassed, inhibited or untested | {R['safeguard_points']} |
| The next shift or the permit log was not told | {R['handover_points']} |
| People are in danger right now | {R['immediate_danger_points']} |
| The equipment is on the safety-critical list | {R['critical_asset_points']} |
| The same problem was closed as fixed and has come back | {R['recurrence_points']} |

An open report never expires. It keeps counting until someone closes it with the action taken.

Potential levels by hazard:

| Hazard | Potential level |
|---|---|
{hazards}

## Part 3. Verdicts, who acts and by when

| Verdict | Score | What happens | Who decides | Deadline |
|---|---|---|---|---|
| ACT NOW | {R['thresholds']['ACT NOW']} or more | Stop work on the equipment and make it safe | Shift supervisor acts at once. Only the Safety Manager can approve restart | Immediately |
| ESCALATE | {R['thresholds']['ESCALATE']} to {R['thresholds']['ACT NOW'] - 1} | Safety Manager reviews and assigns an owner | Safety Manager | Within 24 hours |
| WATCH | {R['thresholds']['WATCH']} to {R['thresholds']['ESCALATE'] - 1} | Supervisor assigns an owner, who fixes it or files a plan | Area supervisor | Within 7 days |
| LOG | below {R['thresholds']['WATCH']} | Recorded for trends | Nobody | None |

Fixed overrides:

- **H1.** A potential level 4 hazard with a safety device missing, together with a repeat report, a handover gap or people in danger, is always ACT NOW.
- **H2.** People in danger right now from a potential level 3 or 4 hazard is at least ESCALATE.
- **H3.** A potential level 1 hazard never goes above WATCH.

## Part 4. Human decisions

- An agent never stops or restarts work by itself. ACT NOW and ESCALATE verdicts wait for the Safety Manager's decision.
- The Safety Manager can APPROVE the verdict, DOWNGRADE it with a written reason, or CLOSE it by recording the action taken.
- A stop-work stays in force until a CLOSE decision records the fix.
- A report can only be closed with the action that was taken. "Briefed the team" is not a fix for an equipment defect.
- Every decision is stored. If the same problem is reported again after it was closed as fixed, the score goes up.
- Night-shift stop-work decisions are also phoned to the Operations Manager, {S['operations_manager']}.

## Part 5. Area supervisors

| Area | Supervisor who acts first |
|---|---|
{areas}
"""
    (HERE / "eastport_safety_rules.md").write_text(doc)
    print("wrote eastport_safety_rules.md")


if __name__ == "__main__":
    main()
