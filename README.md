# SlotSure API

SlotSure is a small reservation API built to demonstrate correctness under concurrent bookings. It prevents overlapping slots for the same owner and enforces capacity using an atomic database transaction.

## Features

- Create appointment slots
- Reject overlapping slots
- Reserve the final capacity safely
- Return the original reservation for repeated idempotency keys
- Cancel reservations
- Optional API-key protection
- OpenAPI documentation
- Concurrent booking tests

## Stack

- Python 3.9+
- FastAPI
- SQLite for local development
- Uvicorn

The reservation service is isolated from HTTP code, so its atomic transaction can be moved to PostgreSQL with a row lock or advisory lock in a later production version.

## Local setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -e ".[dev]"
cp .env.example .env
uvicorn app:app --reload
```

Open:

- API docs: http://127.0.0.1:8000/docs
- OpenAPI: http://127.0.0.1:8000/openapi.json

## Example requests

Create a slot:

```bash
curl -X POST http://127.0.0.1:8000/slots \
  -H 'Content-Type: application/json' \
  -d '{"owner_id":"doctor-1","title":"Consultation","starts_at":"2026-12-23T10:00:00","ends_at":"2026-12-23T11:00:00","capacity":1}'
```

Reserve it:

```bash
curl -X POST 'http://127.0.0.1:8000/slots/SLOT_ID/reservations' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: booking-001' \
  -d '{"customer_id":"customer-1"}'
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Limitations

- SQLite is suitable for a local demo, not a horizontally scaled deployment.
- Authentication is API-key based and does not implement users or roles.
- PostgreSQL row locking would be required for a deployed multi-instance version.
