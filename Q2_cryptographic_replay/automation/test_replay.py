
import hashlib
import hmac
import json
import time
import requests

BASE_URL = "http://127.0.0.1:8001"
SERVER_SECRET = b"frugal-local-test-secret-2026"
MAX_REPLAY_GAP_MS = 150


def log(message):
    print(f"[{time.strftime('%H:%M:%S')}] {message}")


def main():
    session = requests.Session()

    print("\n========== Q2 CRYPTOGRAPHIC REPLAY TEST ==========\n")

    # STEP 1: Create transaction
    log("STEP 1: Creating transaction")

    response = session.post(
        f"{BASE_URL}/transactions",
        timeout=5
    )

    assert response.status_code == 201, (
        f"Transaction creation failed: {response.status_code} "
        f"{response.text}"
    )

    transaction_id = response.headers.get("X-Transaction-ID")
    challenge_data = response.json()["challenge"]
    chain_seed = response.json()["chain_seed"]

    assert transaction_id, "Missing transaction ID"
    assert chain_seed, "Missing hash-chain seed"

    log(f"Transaction ID: {transaction_id}")

    # STEP 2: Extract challenge information
    nonce = challenge_data["nonce"]
    server_timestamp = challenge_data["timestamp"]
    salt = challenge_data["salt"]
    challenge_token = challenge_data["challenge_token"]

    log(f"Challenge nonce: {nonce}")
    log(f"Server timestamp: {server_timestamp}")
    log(f"Salt sequence: {salt}")
    log(f"Initial chain seed: {chain_seed}")

    # STEP 3: Prepare exact raw request body
    raw_body = json.dumps(
        {"balance": 12500, "currency": "INR"},
        separators=(",", ":")
    ).encode("utf-8")

    local_timestamp = time.time_ns() // 1000

    # STEP 4: Generate HMAC-SHA512
    hmac_message = (
        raw_body.decode("utf-8")
        + str(local_timestamp)
        + salt
    )

    mac = hmac.new(
        SERVER_SECRET,
        hmac_message.encode("utf-8"),
        hashlib.sha512
    ).hexdigest()

    # STEP 5: Generate SHA-256 hash-chain value
    chain_message = (
        chain_seed
        + transaction_id
        + raw_body.decode("utf-8")
        + str(local_timestamp)
        + challenge_token
    )

    chain_hash = hashlib.sha256(
        chain_message.encode("utf-8")
    ).hexdigest()

    log(f"Generated HMAC-SHA512: {mac[:20]}...")
    log(f"Generated SHA-256 chain: {chain_hash[:20]}...")

    headers = {
        "Content-Type": "application/json",
        "X-Frugal-Mac": mac,
        "X-Frugal-Timestamp": str(local_timestamp),
        "X-Challenge-Token": challenge_token,
        "X-Frugal-Chain": chain_hash
    }

    url = f"{BASE_URL}/transactions/{transaction_id}"

    # STEP 6: Send original authenticated PUT
    print("\nSTEP 6: Sending authenticated PUT request")

    first_response = session.put(
        url,
        data=raw_body,
        headers=headers,
        timeout=5
    )

    first_put_completed = time.perf_counter_ns()

    print("Original PUT status:", first_response.status_code)
    print("Original PUT response:", first_response.text)

    assert first_response.status_code == 200, (
        f"Original PUT failed: {first_response.status_code} "
        f"{first_response.text}"
    )

    assert first_response.json().get("chain_verified") is True, (
        "Server did not confirm hash-chain verification"
    )

    print("PASS: HMAC authentication verified.")
    print("PASS: SHA-256 hash-chain verified.")

    # STEP 7: Replay the exact same packet
    print("\nSTEP 7: Performing exact packet replay")

    replay_dispatch = time.perf_counter_ns()

    replay_gap_ms = (
        replay_dispatch - first_put_completed
    ) / 1_000_000

    replay_response = session.put(
        url,
        data=raw_body,
        headers=headers,
        timeout=5
    )

    replay_duration_ms = (
        time.perf_counter_ns() - replay_dispatch
    ) / 1_000_000

    print("Replay HTTP status:", replay_response.status_code)
    print("Replay response:", replay_response.text)
    print(f"Replay dispatch gap: {replay_gap_ms:.3f} ms")
    print(f"Replay request duration: {replay_duration_ms:.3f} ms")

    # STEP 8: Validate timing
    print("\n========== SECURITY ASSERTIONS ==========")

    assert replay_gap_ms <= MAX_REPLAY_GAP_MS, (
        f"Replay timing failure: {replay_gap_ms:.3f} ms"
    )

    print("PASS: Replay dispatched within 150 ms.")

    # STEP 9: Validate replay protection
    if replay_response.status_code in (409, 422):
        print("PASS: Duplicate packet rejected.")
        print("PASS: Replay protection is working.")

    elif replay_response.status_code in (200, 201):
        raise RuntimeError(
            "HIGH-RISK VULNERABILITY: Duplicate packet accepted."
        )

    else:
        raise RuntimeError(
            f"Unexpected replay response: "
            f"{replay_response.status_code} "
            f"{replay_response.text}"
        )

    # FINAL SUMMARY
    print("\n========== FINAL SECURITY TEST SUMMARY ==========")
    print("Transaction creation: PASSED")
    print("Dynamic challenge extraction: PASSED")
    print("HMAC-SHA512 authentication: PASSED")
    print("SHA-256 hash-chain verification: PASSED")
    print("Original PUT update: PASSED")
    print("Exact packet replay: PASSED")
    print("150 ms timing requirement: PASSED")
    print("Replay protection: PASSED")

    print("\nOVERALL RESULT: Q2 SECURITY TEST PASSED")


if __name__ == "__main__":
    main()
