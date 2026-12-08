"""Exports the workflow graph: Mermaid text from Agent Framework's WorkflowViz, drawn to PNG and SVG with headless Chrome.

  ~/.venvs/nearmiss-af/bin/python af_workflow/diagram.py      -> af_workflow/nearmiss_workflow.{mmd,png,svg}
"""
import base64
import json
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websocket

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from agent_framework import WorkflowViz  # noqa: E402
from workflow import build  # noqa: E402

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>body{margin:0;background:#fff;font-family:Arial}#g{padding:30px;display:inline-block}</style>
<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script></head><body><div id="g"><pre class="mermaid">__M__</pre></div>
<script>mermaid.initialize({startOnLoad:true,theme:"neutral",flowchart:{curve:"basis",nodeSpacing:40,rankSpacing:55}});</script></body></html>"""


def main():
    mmd = WorkflowViz(build()).to_mermaid()
    (HERE / "nearmiss_workflow.mmd").write_text(mmd)
    html = Path(tempfile.mkdtemp()) / "g.html"
    html.write_text(PAGE.replace("__M__", mmd))
    proc = subprocess.Popen([CHROME, "--headless=new", "--remote-debugging-port=9371", f"--user-data-dir={tempfile.mkdtemp()}",
                             "--allow-file-access-from-files", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                tabs = json.load(urllib.request.urlopen("http://127.0.0.1:9371/json"))
                break
            except Exception:
                time.sleep(0.2)
        ws = websocket.create_connection(next(t for t in tabs if t["type"] == "page")["webSocketDebuggerUrl"], timeout=60)
        n = [0]

        def call(method, **params):
            n[0] += 1
            ws.send(json.dumps({"id": n[0], "method": method, "params": params}))
            while True:
                m = json.loads(ws.recv())
                if m.get("id") == n[0]:
                    return m.get("result", {})

        call("Emulation.setDeviceMetricsOverride", width=1100, height=1400, deviceScaleFactor=2, mobile=False)
        call("Page.navigate", url=html.as_uri())
        for _ in range(60):
            ok = call("Runtime.evaluate", expression="!!document.querySelector('#g svg')", returnByValue=True)["result"].get("value")
            if ok:
                break
            time.sleep(0.5)
        else:
            err = call("Runtime.evaluate", expression="document.body.innerText.slice(0,300)", returnByValue=True)["result"].get("value")
            raise RuntimeError("mermaid did not draw: " + str(err))
        time.sleep(0.5)
        svg = call("Runtime.evaluate", expression="document.querySelector('#g svg').outerHTML", returnByValue=True)["result"]["value"]
        (HERE / "nearmiss_workflow.svg").write_text(svg)
        box = call("Runtime.evaluate", expression="JSON.stringify(document.querySelector('#g').getBoundingClientRect())", returnByValue=True)["result"]["value"]
        b = json.loads(box)
        png = call("Page.captureScreenshot", format="png", clip={"x": 0, "y": 0, "width": b["width"], "height": b["height"], "scale": 1})["data"]
        (HERE / "nearmiss_workflow.png").write_bytes(base64.b64decode(png))
        print("saved nearmiss_workflow.mmd / .svg / .png")
    finally:
        proc.terminate()


if __name__ == "__main__":
    main()
