import json
import logging
import os
from pathlib import Path

import azure.functions as func

import access
import engine
import service

WEB = Path(__file__).parent / "web"

LEVEL = func.AuthLevel.ANONYMOUS if os.getenv("NEARMISS_ANONYMOUS") == "1" else func.AuthLevel.FUNCTION
app = func.FunctionApp(http_auth_level=LEVEL)


def reply(fn):
    try:
        return func.HttpResponse(json.dumps(fn()), mimetype="application/json")
    except access.Denied as e:
        return func.HttpResponse(json.dumps({"error": str(e)}), status_code=e.status, mimetype="application/json")
    except engine.EngineError as e:
        return func.HttpResponse(json.dumps({"error": str(e)}), status_code=400, mimetype="application/json")
    except Exception as e:
        logging.exception("engine failure")
        return func.HttpResponse(json.dumps({"error": f"engine failure: {e}"}), status_code=500, mimetype="application/json")


def body(req):
    try:
        data = req.get_json()
    except ValueError:
        data = {}
    return data if isinstance(data, dict) else {}


@app.route(route="health", methods=["GET"], auth_level=func.AuthLevel.ANONYMOUS)
def health(req: func.HttpRequest) -> func.HttpResponse:
    return reply(service.health)


@app.route(route="assets/resolve", methods=["GET"])
def resolve_asset(req: func.HttpRequest) -> func.HttpResponse:
    return reply(lambda: service.resolve_asset(req.params.get("q", "")))


@app.route(route="reports", methods=["POST"])
def file_report(req: func.HttpRequest) -> func.HttpResponse:
    data = body(req)
    dry = str(req.params.get("dry_run", data.get("dry_run", ""))).lower() in ("1", "true", "yes")
    return reply(lambda: service.file_report(data, dry_run=dry))


@app.route(route="reports/file", methods=["GET"])
def file_report_get(req: func.HttpRequest) -> func.HttpResponse:
    return reply(lambda: service.file_report(dict(req.params)))


@app.route(route="decisions/record", methods=["GET"])
def record_decision_get(req: func.HttpRequest) -> func.HttpResponse:
    return reply(lambda: service.record_decision(dict(req.params)))


@app.route(route="reports/{report_id}", methods=["GET"])
def get_report(req: func.HttpRequest) -> func.HttpResponse:
    return reply(lambda: service.get_report(req.route_params["report_id"]))


@app.route(route="decisions", methods=["POST"])
def record_decision(req: func.HttpRequest) -> func.HttpResponse:
    return reply(lambda: service.record_decision(body(req)))


@app.route(route="warnings/open", methods=["GET"])
def open_warnings(req: func.HttpRequest) -> func.HttpResponse:
    return reply(lambda: service.open_warnings(limit=int(req.params.get("limit", 8))))


@app.route(route="replays", methods=["GET"])
def list_replays(req: func.HttpRequest) -> func.HttpResponse:
    return reply(service.list_replays)


@app.route(route="replays/{case_id}", methods=["GET"])
def replay(req: func.HttpRequest) -> func.HttpResponse:
    return reply(lambda: service.replay(req.route_params["case_id"]))


@app.route(route="rules", methods=["GET"])
def rules(req: func.HttpRequest) -> func.HttpResponse:
    return reply(service.rules)


@app.route(route="reset", methods=["POST"])
def reset(req: func.HttpRequest) -> func.HttpResponse:
    return reply(service.reset)


# ---------------------------------------------------------------- website: worker and manager pages

PAGE_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
        "img-src 'self' data: blob:; media-src 'self' data: blob:; "
        "connect-src 'self' https://*.api.cognitive.microsoft.com https://*.speech.microsoft.com wss://*.speech.microsoft.com; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'"),
    "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store",
    "Permissions-Policy": "microphone=(self), camera=(self), geolocation=()",
}
WEB_LEVEL = func.AuthLevel.ANONYMOUS


def page(name):
    return func.HttpResponse((WEB / name).read_text(), mimetype="text/html", headers=PAGE_HEADERS)


def ip_of(req):
    return (req.headers.get("x-forwarded-for") or "unknown").split(",")[0].split(":")[0].strip()


@app.route(route="worker", methods=["GET"], auth_level=WEB_LEVEL)
def worker_page(req: func.HttpRequest) -> func.HttpResponse:
    return page("worker.html")


@app.route(route="manager", methods=["GET"], auth_level=WEB_LEVEL)
def manager_page(req: func.HttpRequest) -> func.HttpResponse:
    return page("manager.html")


@app.route(route="app/understand", methods=["POST"], auth_level=WEB_LEVEL)
def app_understand(req: func.HttpRequest) -> func.HttpResponse:
    def go():
        access.worker(req.headers)
        access.limit(ip_of(req), "ai", 20)
        import pipeline
        data = body(req)
        result = pipeline.understand(data.get("text"), data.get("image"), data.get("answer"),
                                     data.get("reporter"), data.get("shift"))
        if result.get("ticket") and data.get("thumb"):
            service.save_photo(result["ticket"], data["thumb"])
        return result
    return reply(go)


@app.route(route="app/file", methods=["POST"], auth_level=WEB_LEVEL)
def app_file(req: func.HttpRequest) -> func.HttpResponse:
    def go():
        access.worker(req.headers)
        access.limit(ip_of(req), "file", 20)
        import pipeline
        ticket = str(body(req).get("ticket") or "").upper()
        result = pipeline.file(ticket)
        photo = service.get_photo(ticket)
        if photo:
            service.save_photo(result["report_id"], photo)
        result["receipt"] = f"{result['report_id']}.{access.receipt(result['report_id'])}"
        return result
    return reply(go)


@app.route(route="app/prepare", methods=["POST"], auth_level=WEB_LEVEL)
def app_prepare(req: func.HttpRequest) -> func.HttpResponse:
    def go():
        access.worker_or_manager(req.headers)
        access.limit(ip_of(req), "brief", 30)
        import pipeline
        data = body(req)
        result = pipeline.prepare_brief(data.get("report_id"), force=bool(data.get("force")))
        return {"status": result["status"]}
    return reply(go)


@app.route(route="app/mine", methods=["GET"], auth_level=WEB_LEVEL)
def app_mine(req: func.HttpRequest) -> func.HttpResponse:
    def go():
        access.worker(req.headers)
        ids = access.verified_ids([i for i in req.params.get("ids", "").split(",") if i][:30])
        return service.worker_view(ids)
    return reply(go)


@app.route(route="app/speech-token", methods=["GET"], auth_level=WEB_LEVEL)
def app_speech_token(req: func.HttpRequest) -> func.HttpResponse:
    def go():
        access.worker_or_manager(req.headers)
        access.limit(ip_of(req), "speech", 60)
        import requests
        region = os.environ["SPEECH_REGION"]
        r = requests.post(f"https://{region}.api.cognitive.microsoft.com/sts/v1.0/issueToken",
                          headers={"Ocp-Apim-Subscription-Key": os.environ["SPEECH_KEY"]}, timeout=15)
        r.raise_for_status()
        return {"token": r.text, "region": region}
    return reply(go)


@app.route(route="app/login", methods=["POST"], auth_level=WEB_LEVEL)
def app_login(req: func.HttpRequest) -> func.HttpResponse:
    return reply(lambda: access.sign_in(body(req).get("code", ""), ip_of(req)))


@app.route(route="app/me", methods=["GET"], auth_level=WEB_LEVEL)
def app_me(req: func.HttpRequest) -> func.HttpResponse:
    return reply(lambda: access.manager(req.headers))


@app.route(route="app/warnings", methods=["GET"], auth_level=WEB_LEVEL)
def app_warnings(req: func.HttpRequest) -> func.HttpResponse:
    def go():
        access.manager(req.headers)
        return service.open_warnings(limit=40)
    return reply(go)


@app.route(route="app/report/{report_id}", methods=["GET"], auth_level=WEB_LEVEL)
def app_report(req: func.HttpRequest) -> func.HttpResponse:
    def go():
        access.manager(req.headers)
        rid = req.route_params["report_id"].upper()
        facts = service.get_report(rid)
        brief = service.brief(rid)
        facts["brief"] = brief if brief and brief["status"] == "ready" else {"status": (brief or {}).get("status", "none")}
        facts["photo"] = service.get_photo(rid)
        return facts
    return reply(go)


@app.route(route="app/decide", methods=["POST"], auth_level=WEB_LEVEL)
def app_decide(req: func.HttpRequest) -> func.HttpResponse:
    def go():
        who = access.manager(req.headers)
        data = body(req)
        by = f"{who['name']} ({who['role']})"
        result = service.record_decision({"report_id": data.get("report_id"), "decision": data.get("decision"),
                                          "decided_by": by, "note": data.get("note")})
        try:
            import pipeline
            facts = service.get_report(result["decision"]["report_id"])
            result["saved_to_memory"] = pipeline.remember_decision(facts, result["decision"]["decision"], by, data.get("note"))
        except Exception:
            logging.exception("memory write failed")
            result["saved_to_memory"] = False
        return result
    return reply(go)


@app.route(route="app/replay/{case_id}", methods=["GET"], auth_level=WEB_LEVEL)
def app_replay(req: func.HttpRequest) -> func.HttpResponse:
    return reply(lambda: service.replay(req.route_params["case_id"]))
