"""Who may do what on the website.

Workers: anyone holding the site code (printed on a QR poster at the site). No name needed.
Managers: a personal sign-in code, stored only as a hash. The server issues a signed session; the name on every
decision comes from that session, never from what is typed.
"""
import base64
import hashlib
import hmac
import json
import os
import time

SESSION_HOURS = 8
_fails = {}
_calls = {}


class Denied(Exception):
    def __init__(self, message, status=401):
        super().__init__(message)
        self.status = status


def _b64(data):
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _secret():
    secret = os.getenv("NEARMISS_SESSION_SECRET", "")
    if len(secret) < 32:
        raise Denied("Manager sign-in is not configured on this server.", 503)
    return secret.encode()


def code_hash(code):
    return hashlib.sha256(" ".join(str(code).split()).upper().encode()).hexdigest()


def managers():
    try:
        return json.loads(os.getenv("NEARMISS_MANAGERS", "{}"))
    except ValueError:
        return {}


def sign_in(code, ip):
    now = time.time()
    fails = [t for t in _fails.get(ip, []) if now - t < 900]
    if len(fails) >= 5:
        raise Denied("Too many wrong codes. Wait 15 minutes.", 429)
    person = managers().get(code_hash(code))
    if not person:
        _fails[ip] = fails + [now]
        raise Denied("That code is not valid.")
    _fails.pop(ip, None)
    payload = {"name": person["name"], "role": person.get("role", "Manager"), "exp": int(now + SESSION_HOURS * 3600)}
    body = _b64(json.dumps(payload).encode())
    sig = _b64(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())
    return {"token": f"{body}.{sig}", **payload}


def manager(headers):
    auth = headers.get("authorization") or headers.get("Authorization") or ""
    token = auth[7:] if auth.lower().startswith("bearer ") else ""
    if "." not in token:
        raise Denied("Sign in as a manager first.")
    body, sig = token.rsplit(".", 1)
    expected = _b64(hmac.new(_secret(), body.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected):
        raise Denied("Your session is not valid. Sign in again.")
    payload = json.loads(_unb64(body))
    if payload.get("exp", 0) < time.time():
        raise Denied("Your session has ended. Sign in again.")
    return payload


def worker(headers):
    site = os.getenv("NEARMISS_SITE_CODE", "")
    given = headers.get("x-site-code") or headers.get("X-Site-Code") or ""
    if not site or not hmac.compare_digest(given.strip().upper(), site.upper()):
        raise Denied("Open NearMiss from the QR code at your site.", 403)
    return True


def worker_or_manager(headers):
    try:
        return worker(headers)
    except Denied:
        return manager(headers)


def limit(ip, kind, per_hour):
    now = time.time()
    key = (ip, kind)
    calls = [t for t in _calls.get(key, []) if now - t < 3600]
    total = [t for k, v in _calls.items() if k[1] == kind for t in v if now - t < 3600]
    if len(calls) >= per_hour or len(total) >= per_hour * 4:
        raise Denied("Too many requests right now. Please try again later.", 429)
    _calls[key] = calls + [now]


def receipt(report_id):
    return _b64(hmac.new(_secret(), f"receipt:{report_id}".encode(), hashlib.sha256).digest())[:16]


def verified_ids(pairs):
    out = []
    for pair in pairs:
        rid, _, sig = pair.partition(".")
        if rid and sig and hmac.compare_digest(sig, receipt(rid.upper())):
            out.append(rid.upper())
    return out
