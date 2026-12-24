
import hashlib
import hmac
import json
import secrets
import time

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse

app = FastAPI(title="Frugal Cryptographic Replay Test API")

SERVER_SECRET = b"frugal-local-test-secret-2026"

transactions = {}
used_macs = set()


def create_challenge():
    nonce = secrets.token_hex(16)
    salt = secrets.token_hex(8)
    server_timestamp = time.time_ns() // 1_000_000

    challenge_data = f"{nonce}:{server_timestamp}:{salt}"

    challenge_token = hmac.new(
        SERVER_SECRET,
        challenge_data.encode(),
        hashlib.sha256
    ).hexdigest()

    return {
        "nonce": nonce,
        "timestamp": server_timestamp,
        "salt": salt,
        "challenge_token": challenge_token
    }


@app.get("/")
def home():
    return {
        "service": "Cryptographic Replay Testing API",
        "status": "running"
    }


@app.post("/transactions", status_code=201)
async def create_transaction():
    transaction_id = secrets.token_hex(8)
    challenge = create_challenge()

    # Initial value of the cryptographic hash chain.
    chain_seed = secrets.token_hex(32)

    transactions[transaction_id] = {
        "challenge": challenge,
        "chain_hash": chain_seed,
        "updated": False,
        "balance": None
    }

    return JSONResponse(
        status_code=201,
        content={
            "message": "Transaction created",
            "challenge": challenge,
            "chain_seed": chain_seed
        },
        headers={
            "X-Transaction-ID": transaction_id
        }
    )


@app.put("/transactions/{transaction_id}")
async def update_transaction(
    transaction_id: str,
    request: Request,
    x_frugal_mac: str = Header(None),
    x_frugal_timestamp: str = Header(None),
    x_challenge_token: str = Header(None),
    x_frugal_chain: str = Header(None)
):
    if transaction_id not in transactions:
        raise HTTPException(
            status_code=404,
            detail="Transaction not found"
        )

    if not all([
        x_frugal_mac,
        x_frugal_timestamp,
        x_challenge_token,
        x_frugal_chain
    ]):
        raise HTTPException(
            status_code=401,
            detail="Missing authentication or hash-chain headers"
        )

    transaction = transactions[transaction_id]
    challenge = transaction["challenge"]

    if not hmac.compare_digest(
        x_challenge_token,
        challenge["challenge_token"]
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid challenge token"
        )

    raw_body = await request.body()

    try:
        timestamp_value = int(x_frugal_timestamp)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid timestamp"
        )

    current_timestamp = time.time_ns() // 1_000

    if abs(current_timestamp - timestamp_value) > 30_000_000:
        raise HTTPException(
            status_code=401,
            detail="Timestamp outside allowed window"
        )

    # Verify HMAC-SHA512 authentication.
    message = (
        raw_body.decode("utf-8")
        + str(timestamp_value)
        + challenge["salt"]
    )

    expected_mac = hmac.new(
        SERVER_SECRET,
        message.encode("utf-8"),
        hashlib.sha512
    ).hexdigest()

    if not hmac.compare_digest(x_frugal_mac, expected_mac):
        raise HTTPException(
            status_code=401,
            detail="Invalid HMAC authentication"
        )

    # Detect exact duplicate packets first.
    replay_key = (
        transaction_id,
        x_frugal_timestamp,
        x_frugal_mac
    )

    if replay_key in used_macs:
        raise HTTPException(
            status_code=409,
            detail="Replay attack detected: duplicate packet rejected"
        )

    # Verify the SHA-256 hash chain.
    chain_message = (
        transaction["chain_hash"]
        + transaction_id
        + raw_body.decode("utf-8")
        + str(timestamp_value)
        + challenge["challenge_token"]
    )

    expected_chain = hashlib.sha256(
        chain_message.encode("utf-8")
    ).hexdigest()

    if not hmac.compare_digest(x_frugal_chain, expected_chain):
        raise HTTPException(
            status_code=401,
            detail="Invalid hash-chain value"
        )

    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON body"
        )

    # Record the authenticated packet.
    used_macs.add(replay_key)

    # Advance the chain only after successful validation.
    transaction["chain_hash"] = expected_chain
    transaction["balance"] = payload.get("balance")
    transaction["updated"] = True

    return {
        "message": "Transaction updated successfully",
        "transaction_id": transaction_id,
        "updated": True,
        "chain_verified": True,
        "chain_hash": expected_chain
    }
