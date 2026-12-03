"""Ground-station telemetry simulator.

Simulates downlink telemetry from a few satellites and exposes it as
Prometheus metrics. A link fault can be injected through the API so that
the alerting pipeline (Prometheus -> Alertmanager -> webhook) can be
demonstrated end to end.
"""

import asyncio
import contextlib
import math
import os
import random
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)

SATELLITES = ["SAT-A", "SAT-B", "SAT-C"]
TICK_SECONDS = float(os.getenv("TICK_SECONDS", "1"))
SNR_HEALTHY_DB = 18.0
SNR_FAULT_PENALTY_DB = 15.0
SNR_ERROR_THRESHOLD_DB = 8.0

SNR = Gauge(
    "groundstation_link_snr_db",
    "Simulated downlink signal-to-noise ratio in dB",
    ["satellite"],
)
BATTERY = Gauge(
    "groundstation_battery_voltage_volts",
    "Simulated spacecraft battery voltage",
    ["satellite"],
)
PACKETS = Counter(
    "groundstation_packets_received_total",
    "Telemetry packets received",
    ["satellite"],
)
PACKET_ERRORS = Counter(
    "groundstation_packet_errors_total",
    "Telemetry packets received with errors",
    ["satellite"],
)
PROCESSING = Histogram(
    "groundstation_packet_processing_seconds",
    "Time spent processing one packet batch",
    buckets=(0.0005, 0.001, 0.0025, 0.005, 0.01, 0.05, 0.1),
)

state: dict = {"degraded": set(), "ticks": 0, "latest": {}}


def simulate_tick(now: float | None = None) -> None:
    """Advance the simulation by one step and update all metrics."""
    now = time.time() if now is None else now
    for index, sat in enumerate(SATELLITES):
        with PROCESSING.time():
            phase = index * 2.0
            snr = SNR_HEALTHY_DB + 2.0 * math.sin(now / 30.0 + phase) + random.uniform(-0.5, 0.5)
            if sat in state["degraded"]:
                snr -= SNR_FAULT_PENALTY_DB
            battery = 28.0 + 0.5 * math.sin(now / 120.0 + phase) + random.uniform(-0.05, 0.05)

            packets = random.randint(5, 10)
            error_probability = 0.3 if snr < SNR_ERROR_THRESHOLD_DB else 0.005
            errors = sum(random.random() < error_probability for _ in range(packets))

            SNR.labels(sat).set(snr)
            BATTERY.labels(sat).set(battery)
            PACKETS.labels(sat).inc(packets)
            PACKET_ERRORS.labels(sat).inc(errors)

            state["latest"][sat] = {
                "snr_db": round(snr, 2),
                "battery_volts": round(battery, 2),
                "degraded": sat in state["degraded"],
            }
    state["ticks"] += 1


async def _simulation_loop() -> None:
    while True:
        simulate_tick()
        await asyncio.sleep(TICK_SECONDS)


@asynccontextmanager
async def lifespan(_: FastAPI):
    simulate_tick()  # metrics exist and /readyz is true right after startup
    task = asyncio.create_task(_simulation_loop())
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="telemetry-sim", lifespan=lifespan)


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}


@app.get("/readyz")
def readyz() -> dict:
    if state["ticks"] == 0:
        raise HTTPException(status_code=503, detail="simulation not started")
    return {"status": "ready", "ticks": state["ticks"]}


@app.get("/telemetry")
def telemetry() -> dict:
    return state["latest"]


@app.post("/fault/degrade/{satellite}")
def degrade(satellite: str) -> dict:
    if satellite not in SATELLITES:
        raise HTTPException(status_code=404, detail=f"unknown satellite {satellite}")
    state["degraded"].add(satellite)
    return {"degraded": sorted(state["degraded"])}


@app.post("/fault/clear")
def clear() -> dict:
    state["degraded"].clear()
    return {"degraded": []}


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
