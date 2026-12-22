import sqlite3
import uuid
from datetime import datetime
from threading import Lock


class SlotNotFoundError(Exception):
    pass


class SlotUnavailableError(Exception):
    pass


class DuplicateRequestError(Exception):
    def __init__(self, reservation):
        super().__init__("Reservation already created")
        self.reservation = reservation


class ReservationService:
    def __init__(self, database="slotsure.sqlite3"):
        self.database = database
        self.lock = Lock()
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.database, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self):
        with self._connect() as connection:
            connection.executescript("""
                PRAGMA journal_mode=WAL;

                CREATE TABLE IF NOT EXISTS slots (
                    id TEXT PRIMARY KEY,
                    owner_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    starts_at TEXT NOT NULL,
                    ends_at TEXT NOT NULL,
                    capacity INTEGER NOT NULL CHECK (capacity > 0)
                );

                CREATE TABLE IF NOT EXISTS reservations (
                    id TEXT PRIMARY KEY,
                    slot_id TEXT NOT NULL,
                    customer_id TEXT NOT NULL,
                    idempotency_key TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'confirmed',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (slot_id) REFERENCES slots(id),
                    UNIQUE (slot_id, customer_id),
                    UNIQUE (slot_id, idempotency_key)
                );

                CREATE INDEX IF NOT EXISTS idx_slots_owner_time
                ON slots(owner_id, starts_at, ends_at);
            """)

    def create_slot(self, owner_id, title, starts_at, ends_at, capacity):
        start = datetime.fromisoformat(starts_at)
        end = datetime.fromisoformat(ends_at)
        if end <= start:
            raise ValueError("ends_at must be after starts_at")

        slot_id = str(uuid.uuid4())
        with self.lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            overlap = connection.execute(
                """
                SELECT id FROM slots
                WHERE owner_id = ?
                  AND starts_at < ?
                  AND ends_at > ?
                LIMIT 1
                """,
                (owner_id, ends_at, starts_at),
            ).fetchone()
            if overlap:
                raise SlotUnavailableError("A slot overlaps an existing slot")

            connection.execute(
                "INSERT INTO slots(id, owner_id, title, starts_at, ends_at, capacity) VALUES (?, ?, ?, ?, ?, ?)",
                (slot_id, owner_id, title, starts_at, ends_at, capacity),
            )
        return self.get_slot(slot_id)

    def get_slot(self, slot_id):
        with self._connect() as connection:
            slot = connection.execute("SELECT * FROM slots WHERE id = ?", (slot_id,)).fetchone()
            if not slot:
                raise SlotNotFoundError("Slot not found")
            reserved = connection.execute(
                "SELECT COUNT(*) AS count FROM reservations WHERE slot_id = ? AND status = 'confirmed'",
                (slot_id,),
            ).fetchone()["count"]
            return {**dict(slot), "reserved": reserved, "available": slot["capacity"] - reserved}

    def reserve(self, slot_id, customer_id, idempotency_key):
        with self.lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")

            existing = connection.execute(
                "SELECT * FROM reservations WHERE slot_id = ? AND idempotency_key = ?",
                (slot_id, idempotency_key),
            ).fetchone()
            if existing:
                raise DuplicateRequestError(dict(existing))

            slot = connection.execute("SELECT * FROM slots WHERE id = ?", (slot_id,)).fetchone()
            if not slot:
                raise SlotNotFoundError("Slot not found")

            reserved = connection.execute(
                "SELECT COUNT(*) AS count FROM reservations WHERE slot_id = ? AND status = 'confirmed'",
                (slot_id,),
            ).fetchone()["count"]
            if reserved >= slot["capacity"]:
                raise SlotUnavailableError("Slot is fully booked")

            reservation_id = str(uuid.uuid4())
            try:
                connection.execute(
                    """
                    INSERT INTO reservations
                    (id, slot_id, customer_id, idempotency_key, status, created_at)
                    VALUES (?, ?, ?, ?, 'confirmed', ?)
                    """,
                    (
                        reservation_id,
                        slot_id,
                        customer_id,
                        idempotency_key,
                        datetime.utcnow().isoformat() + "Z",
                    ),
                )
            except sqlite3.IntegrityError:
                raise DuplicateRequestError(
                    dict(connection.execute(
                        "SELECT * FROM reservations WHERE slot_id = ? AND customer_id = ?",
                        (slot_id, customer_id),
                    ).fetchone())
                )

            row = connection.execute(
                "SELECT * FROM reservations WHERE id = ?", (reservation_id,)
            ).fetchone()
            return dict(row)

    def cancel(self, reservation_id):
        with self.lock, self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT * FROM reservations WHERE id = ?", (reservation_id,)
            ).fetchone()
            if not row:
                raise SlotNotFoundError("Reservation not found")
            connection.execute(
                "UPDATE reservations SET status = 'cancelled' WHERE id = ?",
                (reservation_id,),
            )
            return {**dict(row), "status": "cancelled"}
