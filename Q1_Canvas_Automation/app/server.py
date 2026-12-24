
import asyncio
import random
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

app = FastAPI(title="Canvas Streaming Testbed")

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

SERVER_START_TIME = time.monotonic()

# Live monitoring statistics
metrics = {
    "messages_sent": 0,
    "active_connections": 0,
    "last_message_at": None
}

test_status = {
    "race": "Not tested",
    "circuit_breaker": "Not tested"
}


class BalanceRequest(BaseModel):
    balance: int | float | str


class TestStatusRequest(BaseModel):
    race: str | None = None
    circuit_breaker: str | None = None


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def get_uptime():
    return round(time.monotonic() - SERVER_START_TIME, 2)


@app.get("/")
async def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.websocket("/ws")
async def websocket_stream(websocket: WebSocket):
    await websocket.accept()

    metrics["active_connections"] += 1
    connection_messages = 0

    print(
        f"WebSocket connected. "
        f"Active connections: {metrics['active_connections']}"
    )

    try:
        while True:
            connection_messages += 1
            metrics["messages_sent"] += 1

            timestamp = datetime.now(timezone.utc).isoformat(
                timespec="milliseconds"
            )

            message = {
                "type": "target",
                "sequence": metrics["messages_sent"],
                "connection_sequence": connection_messages,
                "x": random.randint(100, 650),
                "y": random.randint(100, 400),
                "state": "active",
                "color": "#00cc66",
                "timestamp": timestamp,
                "server_uptime": get_uptime()
            }

            await websocket.send_json(message)

            metrics["last_message_at"] = timestamp

            await asyncio.sleep(0.5)

    except WebSocketDisconnect:
        print("Browser disconnected")

    finally:
        metrics["active_connections"] = max(
            0, metrics["active_connections"] - 1
        )

        print(
            f"WebSocket disconnected. "
            f"Active connections: {metrics['active_connections']}"
        )


@app.get("/metrics")
async def get_metrics():
    return {
        "status": "running",
        "messages_sent": metrics["messages_sent"],
        "active_connections": metrics["active_connections"],
        "last_message_at": metrics["last_message_at"],
        "uptime_seconds": get_uptime()
    }


@app.post("/validate-state")
async def validate_state(data: BalanceRequest):
    balance = data.balance

    if type(balance) is not int:
        return JSONResponse(
            status_code=422,
            content={
                "status": "error",
                "error_code": "INVALID_BALANCE",
                "message": "Balance must be a whole number.",
                "received_value": str(balance)
            }
        )

    return {
        "status": "success",
        "message": "Mathematical state validated.",
        "balance": balance
    }


@app.get("/test-status")
async def get_test_status():
    return test_status


@app.post("/test-status")
async def update_test_status(data: TestStatusRequest):
    if data.race is not None:
        test_status["race"] = data.race

    if data.circuit_breaker is not None:
        test_status["circuit_breaker"] = data.circuit_breaker

    return {"status": "updated", **test_status}


@app.get("/health")
async def health():
    return {
        "status": "running",
        "uptime_seconds": get_uptime()
    }
