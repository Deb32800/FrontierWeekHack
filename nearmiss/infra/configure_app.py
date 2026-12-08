"""Creates the site code, the manager sign-in codes and the session secret (once), and pushes them to the function app."""
import hashlib
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
SECRETS = ROOT / ".secrets.json"
sys.path.insert(0, str(ROOT / "api"))
from access import code_hash  # noqa: E402


def env():
    out = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def new_code(prefix):
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return prefix + "-" + "".join(secrets.choice(alphabet) for _ in range(4)) + "-" + "".join(secrets.choice(alphabet) for _ in range(4))


def load():
    if SECRETS.exists():
        return json.loads(SECRETS.read_text())
    code = new_code("MGR")
    data = {"site_code": new_code("EASTPORT"), "session_secret": secrets.token_urlsafe(48),
            "managers": {code_hash(code): {"name": "Maria Okafor", "role": "Safety Manager"}},
            "codes_shown_once": {"Maria Okafor (Safety Manager)": code}}
    SECRETS.write_text(json.dumps(data, indent=2))
    os.chmod(SECRETS, 0o600)
    return data


def add_manager(name, role):
    data = load()
    code = new_code("MGR")
    data["managers"][code_hash(code)] = {"name": name, "role": role}
    data["codes_shown_once"][f"{name} ({role})"] = code
    SECRETS.write_text(json.dumps(data, indent=2))
    print(f"New manager code for {name} ({role}): {code}")


def push():
    e, data = env(), load()
    key = subprocess.run(["az", "cognitiveservices", "account", "keys", "list", "-g", e["RESOURCE_GROUP"],
                          "-n", f"nearmiss-speech-{e['SUFFIX']}", "--query", "key1", "-o", "tsv"],
                         capture_output=True, text=True, check=True).stdout.strip()
    settings = {
        "PROJECT_ENDPOINT": e["PROJECT_ENDPOINT"], "SPEECH_KEY": key, "SPEECH_REGION": e["LOCATION"],
        "NEARMISS_SITE_CODE": data["site_code"], "NEARMISS_SESSION_SECRET": data["session_secret"],
        "NEARMISS_MANAGERS": json.dumps(data["managers"]), "NEARMISS_MEMORY_ENABLED": e.get("NEARMISS_MEMORY_ENABLED", "false"),
        "PYTHON_THREADPOOL_THREAD_COUNT": "16",
    }
    subprocess.run(["az", "functionapp", "config", "appsettings", "set", "-g", e["RESOURCE_GROUP"], "-n", e["NEARMISS_FUNCTION_APP"],
                    "--output", "none", "--settings", *[f"{k}={v}" for k, v in settings.items()]], check=True)
    print("app settings updated")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "add":
        add_manager(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "Manager")
    else:
        push()
