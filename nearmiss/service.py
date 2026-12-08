import engine
from store import Conflict, get_store

_store = None


def store():
    global _store
    if _store is None:
        _store = get_store()
    return _store


def _write(fn, attempts=4):
    for attempt in range(attempts):
        state, etag = store().load()
        result = fn(state)
        try:
            store().save(state, etag)
            return result
        except Conflict:
            if attempt == attempts - 1:
                raise
    return None


def _read(fn):
    state, _ = store().load()
    return fn(state)


def health():
    state, _ = store().load()
    return {"status": "ok", "site": f"{engine.SITE['company']} {engine.SITE['site']}", "assets": len(engine.ASSETS),
            "imported_reports": len(engine.SEED), "reports_filed_through_nearmiss": len(state.get("reports", [])),
            "decisions_recorded": len(state.get("decisions", [])), "replay_cases": [c["case_id"] for c in engine.list_replays()]}


def resolve_asset(q):
    return engine.resolve_asset(q)


def file_report(payload, dry_run=False):
    if dry_run:
        return _read(lambda s: engine.file_report(s, payload, dry_run=True))
    return _write(lambda s: engine.file_report(s, payload))


def get_report(report_id):
    return _read(lambda s: engine.get_report(s, report_id))


def record_decision(payload):
    return _write(lambda s: engine.decide(s, payload))


def open_warnings(limit=10):
    return _read(lambda s: engine.open_warnings(s, limit=limit))


def list_replays():
    return {"cases": engine.list_replays()}


def replay(case_id):
    return engine.replay(case_id)


def rules():
    return engine.rules()


def reset():
    def wipe(state):
        state.clear()
        state.update(engine.new_state())
        return {"status": "reset", "detail": "All reports and decisions filed through NearMiss were removed. The imported 90-day history is back to its starting state."}
    return _write(wipe)


def save_photo(key, data_url):
    if data_url and str(data_url).startswith("data:image/") and len(data_url) < 400_000:
        store().put_photo(key, data_url)
        return True
    return False


def get_photo(key):
    return store().get_photo(key)


def worker_view(ids):
    return _read(lambda s: engine.worker_view(s, ids))


def brief(report_id):
    return _read(lambda s: engine.get_brief(s, str(report_id).upper()))
