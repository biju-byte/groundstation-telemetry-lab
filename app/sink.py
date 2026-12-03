"""Minimal Alertmanager webhook receiver.

Logs every alert it receives and keeps the latest payloads in memory so the
alert flow can be verified without Slack/e-mail credentials.
"""

import logging
from collections import deque

from fastapi import FastAPI, Request

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("alert-sink")

app = FastAPI(title="alert-sink")
received: deque = deque(maxlen=50)


@app.post("/")
async def receive(request: Request) -> dict:
    payload = await request.json()
    alerts = payload.get("alerts", [])
    for alert in alerts:
        labels = alert.get("labels", {})
        logger.info(
            "ALERT status=%s name=%s severity=%s satellite=%s",
            alert.get("status"),
            labels.get("alertname"),
            labels.get("severity"),
            labels.get("satellite", "-"),
        )
    received.appendleft(payload)
    return {"received": len(alerts)}


@app.get("/")
def list_alerts() -> list:
    return list(received)


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}
