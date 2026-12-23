import os

from fastapi import FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from slotsure import (
    DuplicateRequestError,
    ReservationService,
    SlotNotFoundError,
    SlotUnavailableError,
)


app = FastAPI(
    title="SlotSure API",
    description="Concurrency-safe slot reservation API with idempotent booking",
    version="0.1.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
service = ReservationService(os.getenv("SLOTSURE_DATABASE", "/tmp/slotsure.sqlite3"))
API_TOKEN = os.getenv("SLOTSURE_API_TOKEN", "")


class CreateSlotRequest(BaseModel):
    owner_id: str = Field(min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=200)
    starts_at: str
    ends_at: str
    capacity: int = Field(gt=0, le=1000)


class ReserveRequest(BaseModel):
    customer_id: str = Field(min_length=1, max_length=128)


@app.middleware("http")
async def require_api_token(request, call_next):
    if API_TOKEN:
        provided = request.headers.get("x-api-key")
        if provided != API_TOKEN:
            from fastapi.responses import JSONResponse

            return JSONResponse(status_code=401, content={"detail": "Invalid API key"})
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok", "mode": "sqlite-reservation-api"}


@app.post("/slots", status_code=status.HTTP_201_CREATED)
def create_slot(payload: CreateSlotRequest):
    try:
        return service.create_slot(
            payload.owner_id,
            payload.title,
            payload.starts_at,
            payload.ends_at,
            payload.capacity,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    except SlotUnavailableError as error:
        raise HTTPException(status_code=409, detail=str(error))


@app.get("/slots/{slot_id}")
def get_slot(slot_id: str):
    try:
        return service.get_slot(slot_id)
    except SlotNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))


@app.post("/slots/{slot_id}/reservations", status_code=status.HTTP_201_CREATED)
def reserve_slot(
    slot_id: str,
    payload: ReserveRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=1, max_length=128),
):
    try:
        return service.reserve(slot_id, payload.customer_id, idempotency_key)
    except DuplicateRequestError as error:
        return error.reservation
    except SlotNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
    except SlotUnavailableError as error:
        raise HTTPException(status_code=409, detail=str(error))


@app.delete("/reservations/{reservation_id}", status_code=status.HTTP_200_OK)
def cancel_reservation(reservation_id: str):
    try:
        return service.cancel(reservation_id)
    except SlotNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error))
