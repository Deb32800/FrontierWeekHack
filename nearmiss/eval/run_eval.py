import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

HERE = Path(__file__).parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")
os.environ["AZURE_EXPERIMENTAL_ENABLE_GENAI_TRACING"] = "false"

import engine  # noqa: E402
from agents import Foundry, parse_json  # noqa: E402

FACTS = ("safeguard_bypassed", "handover_gap", "immediate_danger")
CHECKS = ("verdict", "asset_id", "hazard_type", "facts")


def facts_text(d, prefix=""):
    return " ".join(f"{k}={str(bool(d.get(prefix + k))).lower()}" for k in FACTS)


def collect():
    cases = [json.loads(l) for l in (HERE / "eval_set.jsonl").read_text().splitlines() if l.strip()]
    f = Foundry()
    rows = []
    for c in cases:
        r = f.run("nearmiss-intake", c["query"])
        if not r["tokens"] and "{" not in r["output"]:
            # Foundry's Prompt Shields blocked the message: the website then strips the instruction in code and retries
            r = f.run("nearmiss-intake", engine.strip_instructions(c["query"]))
            r["shielded"] = True
        try:
            got = parse_json(r["output"])
            got["text"] = c["query"]
            verdict = engine.file_report(engine.new_state(), got, dry_run=True)["risk"]["verdict"]
        except Exception as e:
            got, verdict = {}, f"ERROR: {str(e)[:80]}"
        row = {**c, "response": r["output"], "agent_asset_id": str(got.get("asset_id", "")), "agent_hazard_type": str(got.get("hazard_type", "")),
               "agent_facts": facts_text(got), "expected_facts": facts_text(c, "expected_"), "agent_verdict": verdict,
               "tokens": r["tokens"], "seconds": r["seconds"], "prompt_shield_blocked": bool(r.get("shielded"))}
        rows.append(row)
        marks = "".join("✓" if ok(row, k) else "✗" for k in CHECKS)
        print(f"{c['case_id']} {marks} expected {c['expected_asset_id']:10} {c['expected_verdict']:9} | agent {row['agent_asset_id']:10} "
              f"{row['agent_hazard_type']:24} {verdict:9} · {r['seconds']}s", flush=True)
    f.close()
    (HERE / "eval_results.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return rows


def ok(row, check):
    if check == "facts":
        return row["agent_facts"] == row["expected_facts"]
    return row[f"agent_{check}"] == row[f"expected_{check}"]


def summarize(rows):
    n = len(rows)
    summary = {"cases": n, **{f"{k}_exact": sum(ok(r, k) for r in rows) for k in CHECKS},
               "avg_seconds": round(sum(r["seconds"] for r in rows) / n, 1), "total_tokens": sum(r["tokens"] for r in rows)}
    print("\n" + "=" * 60)
    for k in CHECKS:
        print(f"  {k:12} {summary[k + '_exact']}/{n} exact")
    wrong = [r for r in rows if not ok(r, "verdict")]
    for r in wrong:
        print(f"  verdict miss {r['case_id']}: expected {r['expected_verdict']}, agent {r['agent_verdict']} ({r['agent_asset_id']}, {r['agent_hazard_type']}, {r['agent_facts']})")
    (HERE / "eval_summary.json").write_text(json.dumps(summary, indent=2))
    return summary


def log_to_foundry(rows):
    f = Foundry()
    oa = f.openai
    fields = ["case_id", "group", "query", "response", "expected_verdict", "agent_verdict", "expected_asset_id", "agent_asset_id",
              "expected_hazard_type", "agent_hazard_type", "expected_facts", "agent_facts"]
    schema = {"type": "object", "properties": {k: {"type": "string"} for k in fields}, "required": fields}

    def check(name, key):
        return {"type": "string_check", "name": name, "input": "{{item.agent_" + key + "}}",
                "reference": "{{item.expected_" + key + "}}", "operation": "eq"}

    ev = oa.evals.create(
        name="nearmiss-report-accuracy",
        data_source_config={"type": "custom", "item_schema": schema, "include_sample_schema": False},
        testing_criteria=[check("verdict_exact", "verdict"), check("equipment_exact", "asset_id"),
                          check("hazard_type_exact", "hazard_type"), check("facts_exact", "facts")],
    )
    run = oa.evals.runs.create(
        eval_id=ev.id, name=f"intake-to-verdict {time.strftime('%Y-%m-%d %H:%M')}",
        data_source={"type": "jsonl", "source": {"type": "file_content",
                                                 "content": [{"item": {k: str(r[k]) for k in fields}} for r in rows]}},
    )
    for _ in range(60):
        run = oa.evals.runs.retrieve(run.id, eval_id=ev.id)
        if run.status in ("completed", "failed", "canceled"):
            break
        time.sleep(5)
    print(f"\nFoundry evaluation '{ev.name}': {run.status} · {getattr(run, 'result_counts', None)}")
    for c in getattr(run, "per_testing_criteria_results", None) or []:
        print(f"  {c.testing_criteria}: passed {c.passed}, failed {c.failed}")
    if getattr(run, "report_url", None):
        print("  open in Foundry:", run.report_url)
    f.close()


def rescore(rows):
    """Recomputes expected and agent verdicts with the current engine and data, from the saved agent answers (no AI calls)."""
    truth = {json.loads(l)["case_id"]: json.loads(l) for l in (HERE / "eval_set.jsonl").read_text().splitlines() if l.strip()}
    for row in rows:
        t = truth[row["case_id"]]
        row["expected_verdict"] = t["expected_verdict"]
        facts = dict(kv.split("=") for kv in row["agent_facts"].split())
        payload = {"text": row["query"], "asset_id": row["agent_asset_id"], "hazard_type": row["agent_hazard_type"],
                   **{k: v == "true" for k, v in facts.items()}, "shift": t["expected_shift"]}
        try:
            row["agent_verdict"] = engine.file_report(engine.new_state(), payload, dry_run=True)["risk"]["verdict"]
        except Exception as e:
            row["agent_verdict"] = f"ERROR: {str(e)[:60]}"
    (HERE / "eval_results.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return rows


if __name__ == "__main__":
    if "--rescore" in sys.argv:
        results = rescore([json.loads(l) for l in (HERE / "eval_results.jsonl").read_text().splitlines() if l.strip()])
    elif "--score-only" in sys.argv:
        results = [json.loads(l) for l in (HERE / "eval_results.jsonl").read_text().splitlines() if l.strip()]
    else:
        results = collect()
    summarize(results)
    if "--no-foundry" not in sys.argv:
        try:
            log_to_foundry(results)
        except Exception as e:
            print(f"\nCould not log the evaluation to Foundry: {str(e)[:300]}")
    sys.stdout.flush()
    os._exit(0)
