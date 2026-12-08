"""Opens the NearMiss workflow in Microsoft Agent Framework DevUI (a local web page) to show the graph and run it.

  ~/.venvs/nearmiss-af/bin/python af_workflow/devui.py      then open http://localhost:8090
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from agent_framework.devui import serve  # noqa: E402
from workflow import build  # noqa: E402

if __name__ == "__main__":
    serve(entities=[build()], port=8090, auto_open="--no-open" not in sys.argv, auth_enabled=False)
