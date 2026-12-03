import pytest
from fastapi.testclient import TestClient

from app.main import SATELLITES, app, simulate_tick, state


@pytest.fixture()
def client():
    state["degraded"].clear()
    with TestClient(app) as test_client:
        yield test_client
    state["degraded"].clear()


def test_healthz(client):
    assert client.get("/healthz").json() == {"status": "ok"}


def test_ready_after_startup(client):
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json()["ticks"] >= 1


def test_telemetry_lists_all_satellites(client):
    assert set(client.get("/telemetry").json()) == set(SATELLITES)


def test_unknown_satellite_returns_404(client):
    assert client.post("/fault/degrade/SAT-X").status_code == 404


def test_fault_lowers_snr_and_clear_restores_it(client):
    client.post("/fault/degrade/SAT-B")
    simulate_tick()
    data = client.get("/telemetry").json()
    assert data["SAT-B"]["snr_db"] < 8
    assert data["SAT-A"]["snr_db"] > 14

    client.post("/fault/clear")
    simulate_tick()
    assert client.get("/telemetry").json()["SAT-B"]["snr_db"] > 14


def test_metrics_exposed(client):
    body = client.get("/metrics").text
    assert "groundstation_link_snr_db" in body
    assert "groundstation_packets_received_total" in body
