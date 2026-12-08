"""Deploys the NearMiss workflow into Microsoft Foundry as a code-based hosted agent named nearmiss-workflow.

  ~/.venvs/nearmiss-af/bin/python af_workflow/deploy_hosted.py
Uploads a zip of the code with its libraries already installed for Linux (bundled), so Foundry has nothing to build,
then runs main.py. No Docker needed.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from azure.ai.projects import AIProjectClient
from azure.ai.projects.models import CodeConfiguration, HostedAgentDefinition, ProtocolVersionRecord
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

HERE = Path(__file__).parent
ROOT = HERE.parent
load_dotenv(ROOT / ".env")
NAME = "nearmiss-workflow"
REQUIREMENTS = """agent-framework-core==1.26.0
agent-framework-foundry==1.16.2
agent-framework-foundry-hosting==1.0.0b261112
azure-identity
python-dotenv
requests
"""


def package():
    build = Path(tempfile.mkdtemp())
    (build / "requirements.txt").write_text(REQUIREMENTS)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--target", str(build), "--implementation", "cp",
                    "--python-version", "3.13", "--only-binary=:all:", "--platform", "manylinux_2_28_x86_64",
                    "--platform", "manylinux_2_17_x86_64", "--platform", "manylinux2014_x86_64",
                    "-r", str(build / "requirements.txt")], check=True)
    for f in (HERE / "hosted" / "main.py", HERE / "workflow.py"):
        (build / f.name).write_bytes(f.read_bytes())
    path = Path(tempfile.mkdtemp()) / "nearmiss_workflow.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(build.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts and f.suffix != ".pyc":
                z.write(f, f.relative_to(build).as_posix())
    print(f"bundle {path.stat().st_size / 1e6:.0f} MB")
    return path


def main(protocol_version):
    client = AIProjectClient(endpoint=os.environ["PROJECT_ENDPOINT"], allow_preview=True,
                             credential=DefaultAzureCredential(exclude_managed_identity_credential=True))
    try:
        current = client.agents.get(agent_name=NAME).as_dict()
        if current["versions"]["latest"]["definition"].get("kind") == "workflow":
            client.agents.delete(agent_name=NAME)
            print("removed the retired portal workflow of the same name")
    except Exception:
        pass
    definition = HostedAgentDefinition(
        cpu="0.5", memory="1Gi",
        environment_variables={k: os.environ[k] for k in ("PROJECT_ENDPOINT", "NEARMISS_API_URL", "NEARMISS_API_KEY")}
                              | {"NEARMISS_HOSTED": "1"},
        code_configuration=CodeConfiguration(runtime="python_3_13", entry_point=["python", "main.py"],
                                             dependency_resolution="bundled"),
        protocol_versions=[ProtocolVersionRecord(protocol="responses", version=protocol_version)],
    )
    zip_path = package()
    with zip_path.open("rb") as code:
        version = client.agents.create_version_from_code(
            NAME, definition=definition, code=code,
            code_zip_sha256=hashlib.sha256(zip_path.read_bytes()).hexdigest(),
            description="NearMiss workflow (Microsoft Agent Framework): Router, Intake, Pattern + engine, Precedent, Brief, "
                        "Safety Manager decision, Recorder, Replay. Calls the six NearMiss Foundry agents.",
            connection_timeout=60, read_timeout=900, retry_total=0)
    print("created version", version.version, "status", getattr(version, "status", None))
    return client


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "1.0.0")
