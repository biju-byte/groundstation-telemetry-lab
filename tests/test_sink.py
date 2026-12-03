from fastapi.testclient import TestClient

from app.sink import app, received

client = TestClient(app)


def test_sink_stores_alerts():
    received.clear()
    payload = {
        "alerts": [
            {
                "status": "firing",
                "labels": {"alertname": "TelemetryLinkSNRLow", "severity": "critical"},
            }
        ]
    }
    assert client.post("/", json=payload).json() == {"received": 1}
    assert client.get("/").json()[0]["alerts"][0]["status"] == "firing"
