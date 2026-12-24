
# Q2 – Cryptographic Replay Testing, Stateful Nonces & Hash-Chain API Chaining

## 1. Project Overview

This project implements a local API testing environment to demonstrate cryptographic authentication, dynamic challenge tokens, stateful nonce handling, SHA-256 hash-chain verification, and replay attack detection.

A custom FastAPI mock server is used because standard public mock APIs do not provide the required cryptographic challenge and replay-protection mechanisms.

The automation script performs API requests, generates authentication headers, verifies the hash chain, and attempts to replay an identical authenticated request.

## 2. Technologies Used

- Python 3.12
- FastAPI
- Uvicorn
- Requests
- HMAC-SHA512
- SHA-256
- JSON
- PowerShell
- Visual Studio Code

## 3. Project Structure

```text
Q2_cryptographic_replay/
│
├── app/
│   └── server.py
│
├── automation/
│   └── test_replay.py
│
├── requirements.txt
├── README.md
└── Q2_test_results.txt
```

## 4. System Architecture

The project follows this workflow:

1. Automation sends a POST request to create a transaction.
2. The server generates a transaction ID and dynamic challenge.
3. Automation extracts the transaction ID from the response header.
4. Automation extracts the nonce, server timestamp, salt, challenge token, and initial hash-chain seed.
5. Automation generates an HMAC-SHA512 authentication value.
6. Automation calculates a SHA-256 hash-chain value.
7. Automation sends an authenticated PUT request.
8. The server validates the challenge token, timestamp, HMAC, and hash-chain value.
9. The server updates the transaction and advances the hash chain.
10. Automation immediately resends the exact same request.
11. The server detects the duplicate packet and rejects it with HTTP 409.

## 5. Cryptographic Implementation

### Dynamic Challenge Generation

The server generates:

- Random nonce
- Server timestamp
- Random salt
- HMAC-SHA256 challenge token

The challenge token is generated using the server secret and challenge information.

### HMAC-SHA512 Authentication

The automation generates an HMAC-SHA512 value using:

- Exact raw transaction body
- Localized microsecond timestamp
- Server-generated salt

The server independently calculates and verifies the authentication value.

### SHA-256 Hash-Chain Verification

The server creates an initial random hash-chain seed during transaction creation.

The automation calculates the next chain value using:

- Previous chain hash
- Transaction ID
- Exact raw request body
- Localized microsecond timestamp
- Challenge token

The server independently verifies the calculated hash before updating the transaction.

After successful validation, the chain advances to the newly verified hash.

### Replay Attack Detection

The automation resends the exact same authenticated packet, including:

- Identical request body
- Identical timestamp
- Identical HMAC token
- Identical challenge token
- Identical hash-chain value

The server detects the duplicate authenticated packet and returns HTTP 409 Conflict.

## 6. Setup Instructions

### Step 1: Create and activate virtual environment

If using the shared virtual environment:

```powershell
..\venv\Scripts\Activate.ps1
```

### Step 2: Install dependencies

```powershell
pip install -r requirements.txt
```

### Step 3: Start the local API server

Run from the project root:

```powershell
python -m uvicorn app.server:app --reload --port 8001
```

Server URL:

```text
http://127.0.0.1:8001/
```

### Step 4: Execute automation

Open a second terminal in the project root and run:

```powershell
python automation/test_replay.py
```

### Step 5: Save test results

```powershell
python automation/test_replay.py | Tee-Object -FilePath Q2_test_results.txt
```

## 7. Test Results

The latest successful execution demonstrated:

| Test Scenario | Expected Result | Actual Result |
|---|---|---|
| Transaction creation | HTTP 201 | HTTP 201 |
| Original authenticated PUT | HTTP 200 | HTTP 200 |
| HMAC authentication | Valid | Passed |
| Hash-chain verification | Valid | Passed |
| Duplicate replay request | HTTP 409 or 422 | HTTP 409 |
| Replay dispatch timing | Within 150 ms | 0.733 ms |

### Final Execution Summary

```text
Transaction creation: PASSED
Dynamic challenge extraction: PASSED
HMAC-SHA512 authentication: PASSED
SHA-256 hash-chain verification: PASSED
Original PUT update: PASSED
Exact packet replay: PASSED
150 ms timing requirement: PASSED
Replay protection: PASSED

OVERALL RESULT: Q2 SECURITY TEST PASSED
```

## 8. Security Validation

The implementation verifies that:

- Invalid challenge tokens are rejected.
- Invalid timestamps are rejected.
- Invalid HMAC values are rejected.
- Invalid hash-chain values are rejected.
- Duplicate authenticated packets are rejected.
- Transaction updates happen only after successful validation.

## 9. Limitations

- This is a local demonstration environment, not a production payment system.
- Transaction and replay state are stored in memory.
- Replay records are not persisted across server restarts.
- The demonstration verifies a single transaction-update hash-chain step.
- The shared test secret is for local assessment testing only.

## 10. Conclusion

The project demonstrates cryptographic API authentication, dynamic challenge handling, HMAC-SHA512 verification, SHA-256 hash-chain validation, and automated replay attack detection.

The automation successfully submits an authenticated transaction update and verifies that an identical replay request is rejected within the required 150 ms dispatch window.
