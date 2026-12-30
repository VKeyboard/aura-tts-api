#!/usr/bin/env python3
"""Keepalive ping: keeps a free-tier API awake (run every 10 min from cron/GitHub Actions)."""
import json, os, sys, time, urllib.request

URL = os.environ.get("AURA_HEALTH_URL", "https://aura-tts-api.onrender.com/health")
TIMEOUT = float(os.environ.get("AURA_PING_TIMEOUT", "90"))

def ping():
    t0 = time.time()
    req = urllib.request.Request(URL, headers={"User-Agent": "aura-keepalive/1.0"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        body = r.read(400).decode("utf-8", "replace")
        return r.status, body, time.time() - t0

if __name__ == "__main__":
    try:
        code, body, secs = ping()
        print(json.dumps({"ok": code == 200, "status": code, "seconds": round(secs, 2), "body": body[:200]}))
        sys.exit(0 if code == 200 else 1)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)[:200]}))
        sys.exit(1)
