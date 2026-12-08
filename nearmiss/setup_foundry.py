import json
import os
import subprocess
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).parent
ENV = ROOT / ".env"
load_dotenv(ENV)

from azure.ai.projects.models import MemoryStoreDefaultDefinition, MemoryStoreDefaultOptions  # noqa: E402

SEED_MEMORIES = [
    ("user_profile", "Safety Manager Maria Okafor's standing instruction: when a relief valve, trip or alarm is removed or "
                     "bypassed on safety-critical equipment, stop work until it is refitted and tested. She has never downgraded such a case."),
    ("user_profile", "Safety Manager Maria Okafor does not accept 'briefed the team' as a fix for an equipment defect. "
                     "A report is closed only when the physical fix is recorded."),
    ("user_profile", "Standing procedure: a night-shift stop-work decision is also phoned to Operations Manager Daniel Reyes, "
                     "and the stop-work is written in the shift handover log before the shift ends."),
    ("chat_summary", "About five weeks ago: lock found missing on the reactor 2 agitator isolator during cleaning. Safety Manager "
                     "Maria Okafor stopped the job until a personal lock was fitted and issued the instruction 'no work on any "
                     "equipment without a personal lock, no exceptions'."),
    ("chat_summary", "About six weeks ago: forklift crossed the loading bay pedestrian crossing without stopping. The loading bay "
                     "supervisor closed it after a toolbox talk with no physical change. The Safety Manager later said the next "
                     "report on that crossing must get a physical fix such as a mirror or a barrier."),
]


def set_env(key, value):
    lines = [l for l in ENV.read_text().splitlines() if not l.startswith(f"{key}=")]
    lines.append(f"{key}={value}")
    ENV.write_text("\n".join(lines) + "\n")
    os.environ[key] = value


def az(*args, body=None):
    cmd = ["az", *args]
    if body is not None:
        cmd += ["--body", json.dumps(body)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[:600])
    return r.stdout


def project_arm_id():
    return (f"/subscriptions/{os.environ['AZURE_SUBSCRIPTION_ID']}/resourceGroups/{os.environ['RESOURCE_GROUP']}"
            f"/providers/Microsoft.CognitiveServices/accounts/{os.environ['FOUNDRY_RESOURCE_NAME']}"
            f"/projects/{os.environ['PROJECT_NAME']}")


def ensure_engine_connection(f):
    from agents import ENGINE_CONNECTION
    url = f"https://management.azure.com{project_arm_id()}/connections/{ENGINE_CONNECTION}?api-version=2025-06-01"
    az("rest", "--method", "PUT", "--url", url, body={"properties": {
        "category": "CustomKeys", "authType": "CustomKeys", "target": os.environ["NEARMISS_API_URL"],
        "isSharedToAll": True, "credentials": {"keys": {"x-functions-key": os.environ["NEARMISS_API_KEY"]}},
        "metadata": {"purpose": "NearMiss engine API key"}}})
    conn = f.client.connections.get(ENGINE_CONNECTION)
    set_env("NEARMISS_ENGINE_CONNECTION_ID", conn.id)
    print(f"engine connection: {conn.name}")
    return conn.id


def ensure_vector_store(f, rebuild=False):
    vs_id = os.getenv("NEARMISS_VECTOR_STORE_ID")
    if vs_id and not rebuild:
        try:
            f.openai.vector_stores.retrieve(vs_id)
            print(f"knowledge base: reusing {vs_id}")
            return vs_id
        except Exception:
            pass
    file_ids = []
    for path in sorted((ROOT / "kb").glob("*.md")):
        with open(path, "rb") as fh:
            file_ids.append(f.openai.files.create(file=fh, purpose="assistants").id)
    vs = f.openai.vector_stores.create(name="nearmiss-knowledge", file_ids=file_ids)
    for _ in range(90):
        vs = f.openai.vector_stores.retrieve(vs.id)
        if vs.file_counts.in_progress == 0:
            break
        time.sleep(2)
    print(f"knowledge base: {vs.id} files completed={vs.file_counts.completed} failed={vs.file_counts.failed}")
    set_env("NEARMISS_VECTOR_STORE_ID", vs.id)
    return vs.id


def ensure_memory(f, reseed=False):
    from agents import MEMORY_SCOPE, MEMORY_STORE, MINI
    stores = f.client.beta.memory_stores
    if MEMORY_STORE not in {s.name for s in stores.list()}:
        stores.create(
            name=MEMORY_STORE,
            description="NearMiss: Safety Manager decisions, standing instructions and procedures at Eastport Plant",
            definition=MemoryStoreDefaultDefinition(
                chat_model=MINI, embedding_model=os.getenv("EMBEDDING_DEPLOYMENT_NAME", "text-embedding-3-small"),
                options=MemoryStoreDefaultOptions(user_profile_enabled=True, chat_summary_enabled=True,
                                                  procedural_memory_enabled=True),
            ),
        )
        reseed = True
        print(f"memory store: created {MEMORY_STORE}")
    if reseed:
        try:
            have = {getattr(m, "content", "")[:60] for m in stores.list_memories(MEMORY_STORE, scope=MEMORY_SCOPE)}
            for kind, content in SEED_MEMORIES:
                if content[:60] in have:
                    continue
                for attempt in range(5):
                    try:
                        stores.create_memory(MEMORY_STORE, scope=MEMORY_SCOPE, content=content, kind=kind)
                        break
                    except Exception:
                        if attempt == 4:
                            raise
                        time.sleep(4 * (attempt + 1))
        except Exception as e:
            print(f"memory store: seeding failed ({str(e)[:160]}), memory disabled for now")
            set_env("NEARMISS_MEMORY_ENABLED", "false")
            return False
        print(f"memory store: seeded {len(SEED_MEMORIES)} memories")
    else:
        print(f"memory store: reusing {MEMORY_STORE}")
    set_env("NEARMISS_MEMORY_ENABLED", "true")
    return True


def main():
    from agents import Foundry
    f = Foundry()
    if "--anonymous" not in sys.argv:
        ensure_engine_connection(f)
    ensure_vector_store(f, rebuild="--rebuild-kb" in sys.argv)
    ensure_memory(f, reseed="--reseed" in sys.argv)
    print(f"agents: {f.deploy()}")
    if "--lead" in sys.argv or "--all" in sys.argv:
        import multiagent
        multiagent.setup(f)
    f.close()


if __name__ == "__main__":
    main()
    sys.stdout.flush()
    os._exit(0)
