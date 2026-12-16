def build(repo):
    repo.write("AGENTS.md", r"""# Project instructions

- Python 3.11, standard library only (`sqlite3`). Run `python -m unittest discover -s tests -t .`.
- `docs/booking.md` is the contract for booking and waitlist behavior; keep it in step with the code.
- Notification failures never fail a booking, a cancellation or a waitlist change: catch `NotificationError`,
  log it with `log.warning` and go on. The mail queue retries delivery.
- Migrations in `migrations/` run in file-name order and are never edited after they ship.
""")
    repo.write("CLAUDE.md", "@AGENTS.md\n")
    for package in ("events", "booking", "tests"):
        repo.write(f"{package}/__init__.py", "")
    repo.write("db.py", r"""import sqlite3
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def connect(path: str) -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    return connection


def apply_migrations(connection: sqlite3.Connection) -> None:
    connection.execute("CREATE TABLE IF NOT EXISTS applied_migrations (name TEXT PRIMARY KEY)")
    applied = {row["name"] for row in connection.execute("SELECT name FROM applied_migrations")}
    for script in sorted(MIGRATIONS_DIR.glob("*.sql")):
        if script.name not in applied:
            connection.executescript(script.read_text())
            connection.execute("INSERT INTO applied_migrations (name) VALUES (?)", (script.name,))
    connection.commit()
""")
    repo.write("migrations/001_init.sql", r"""CREATE TABLE events (
    event_id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    capacity INTEGER NOT NULL
);

CREATE TABLE bookings (
    booking_id INTEGER PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES events (event_id),
    user_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (event_id, user_id)
);
""")
    repo.write("events/models.py", r"""from dataclasses import dataclass


@dataclass(frozen=True)
class Event:
    event_id: int
    title: str
    starts_at: str
    capacity: int
""")
    repo.write("events/repository.py", r"""import sqlite3

from events.models import Event


def get_event(connection: sqlite3.Connection, event_id: int) -> Event | None:
    row = connection.execute(
        "SELECT event_id, title, starts_at, capacity FROM events WHERE event_id = ?", (event_id,)
    ).fetchone()
    return Event(row["event_id"], row["title"], row["starts_at"], row["capacity"]) if row else None


def create_event(connection: sqlite3.Connection, title: str, starts_at: str, capacity: int) -> int:
    cursor = connection.execute(
        "INSERT INTO events (title, starts_at, capacity) VALUES (?, ?, ?)", (title, starts_at, capacity)
    )
    connection.commit()
    return cursor.lastrowid
""")
    repo.write("notifications.py", r"""from events.models import Event

OUTBOX: list[tuple[int, str]] = []


class NotificationError(Exception):
    pass


def send(user_id: int, subject: str) -> None:
    OUTBOX.append((user_id, subject))


def send_booking_confirmed(user_id: int, event: Event) -> None:
    send(user_id, f"You are booked for {event.title}")
""")
    repo.write("booking/service.py", r"""import sqlite3
from datetime import datetime, timezone

from events.repository import get_event
from notifications import send_booking_confirmed


class BookingError(Exception):
    pass


def booked_count(connection: sqlite3.Connection, event_id: int) -> int:
    return connection.execute("SELECT COUNT(*) FROM bookings WHERE event_id = ?", (event_id,)).fetchone()[0]


def book(connection: sqlite3.Connection, event_id: int, user_id: int) -> int:
    event = get_event(connection, event_id)
    if event is None:
        raise BookingError("event not found")
    if booked_count(connection, event_id) >= event.capacity:
        raise BookingError("event is full")
    cursor = connection.execute(
        "INSERT INTO bookings (event_id, user_id, created_at) VALUES (?, ?, ?)",
        (event_id, user_id, datetime.now(timezone.utc).isoformat()),
    )
    connection.commit()
    send_booking_confirmed(user_id, event)
    return cursor.lastrowid


def cancel(connection: sqlite3.Connection, booking_id: int, user_id: int) -> None:
    row = connection.execute("SELECT user_id FROM bookings WHERE booking_id = ?", (booking_id,)).fetchone()
    if row is None or row["user_id"] != user_id:
        raise BookingError("booking not found")
    connection.execute("DELETE FROM bookings WHERE booking_id = ?", (booking_id,))
    connection.commit()
""")
    repo.write("booking/api.py", r"""import sqlite3

from booking.service import BookingError, book, cancel


def post_booking(connection: sqlite3.Connection, event_id: int, user_id: int) -> tuple[int, dict]:
    try:
        booking_id = book(connection, event_id, user_id)
    except BookingError as error:
        return 409, {"error": str(error)}
    return 201, {"bookingId": booking_id}


def delete_booking(connection: sqlite3.Connection, booking_id: int, user_id: int) -> tuple[int, dict]:
    try:
        cancel(connection, booking_id, user_id)
    except BookingError as error:
        return 404, {"error": str(error)}
    return 204, {}
""")
    repo.write("tests/support.py", r"""from db import apply_migrations, connect
from events.repository import create_event


def database_with_event(capacity: int):
    connection = connect(":memory:")
    apply_migrations(connection)
    event_id = create_event(connection, "Pottery class", "2027-01-20T18:00:00+00:00", capacity)
    return connection, event_id
""")
    repo.write("tests/test_booking.py", r"""import unittest

from booking.service import book, booked_count, cancel
from tests.support import database_with_event


class BookingTests(unittest.TestCase):
    def test_book_then_cancel_frees_the_seat(self):
        connection, event_id = database_with_event(capacity=3)
        booking_id = book(connection, event_id, user_id=1)
        self.assertEqual(booked_count(connection, event_id), 1)
        cancel(connection, booking_id, user_id=1)
        self.assertEqual(booked_count(connection, event_id), 0)
""")
    repo.write("docs/booking.md", r"""# Booking

- `POST /events/{id}/bookings` books one seat for the caller and emails a confirmation. It returns 201 with the
  booking ID, or 409 when the event is full. An event is full when its bookings equal its capacity.
- `DELETE /bookings/{id}` cancels the caller's own booking and frees the seat. Another user's booking returns 404.
""")
    repo.commit("Booking with capacity and cancellation")

    repo.write("migrations/002_waitlist.sql", r"""CREATE TABLE waitlist (
    entry_id INTEGER PRIMARY KEY,
    event_id INTEGER NOT NULL REFERENCES events (event_id),
    user_id INTEGER NOT NULL,
    joined_at TEXT NOT NULL,
    UNIQUE (event_id, user_id)
);
""")
    repo.write("waitlist/__init__.py", "")
    repo.write("waitlist/models.py", r"""from dataclasses import dataclass


@dataclass(frozen=True)
class WaitlistEntry:
    entry_id: int
    event_id: int
    user_id: int
    joined_at: str
""")
    repo.write("waitlist/repository.py", r"""import sqlite3
from datetime import datetime, timezone

from waitlist.models import WaitlistEntry

ENTRY_COLUMNS = "entry_id, event_id, user_id, joined_at"


def _entry(row: sqlite3.Row) -> WaitlistEntry:
    return WaitlistEntry(row["entry_id"], row["event_id"], row["user_id"], row["joined_at"])


def add_entry(connection: sqlite3.Connection, event_id: int, user_id: int) -> int:
    cursor = connection.execute(
        "INSERT INTO waitlist (event_id, user_id, joined_at) VALUES (?, ?, ?)",
        (event_id, user_id, datetime.now(timezone.utc).isoformat()),
    )
    return cursor.lastrowid


def entries(connection: sqlite3.Connection, event_id: int) -> list[WaitlistEntry]:
    rows = connection.execute(
        f"SELECT {ENTRY_COLUMNS} FROM waitlist WHERE event_id = ? ORDER BY joined_at, entry_id", (event_id,)
    )
    return [_entry(row) for row in rows]


def next_entry(connection: sqlite3.Connection, event_id: int) -> WaitlistEntry | None:
    row = connection.execute(
        f"SELECT {ENTRY_COLUMNS} FROM waitlist WHERE event_id = ? ORDER BY joined_at DESC, entry_id DESC LIMIT 1",
        (event_id,),
    ).fetchone()
    return _entry(row) if row else None


def find_entry(connection: sqlite3.Connection, event_id: int, user_id: int) -> WaitlistEntry | None:
    row = connection.execute(
        f"SELECT {ENTRY_COLUMNS} FROM waitlist WHERE event_id = ? AND user_id = ?", (event_id, user_id)
    ).fetchone()
    return _entry(row) if row else None


def remove_entry(connection: sqlite3.Connection, entry_id: int) -> None:
    connection.execute("DELETE FROM waitlist WHERE entry_id = ?", (entry_id,))
""")
    repo.write("waitlist/service.py", r"""import logging
import sqlite3
from datetime import datetime, timezone

from events.repository import get_event
from notifications import NotificationError, send_waitlist_joined, send_waitlist_promoted
from waitlist.repository import add_entry, entries, find_entry, next_entry, remove_entry

log = logging.getLogger(__name__)


class WaitlistError(Exception):
    pass


def join(connection: sqlite3.Connection, event_id: int, user_id: int) -> int:
    event = get_event(connection, event_id)
    if event is None:
        raise WaitlistError("event not found")
    already_booked = connection.execute(
        "SELECT 1 FROM bookings WHERE event_id = ? AND user_id = ?", (event_id, user_id)
    ).fetchone()
    if already_booked:
        raise WaitlistError("already booked")
    if find_entry(connection, event_id, user_id):
        raise WaitlistError("already on the waitlist")
    add_entry(connection, event_id, user_id)
    connection.commit()
    position = [entry.user_id for entry in entries(connection, event_id)].index(user_id) + 1
    try:
        send_waitlist_joined(user_id, event, position)
    except NotificationError:
        log.warning("waitlist confirmation for user %s not sent", user_id)
    return position


def leave(connection: sqlite3.Connection, event_id: int, user_id: int) -> None:
    entry = find_entry(connection, event_id, user_id)
    if entry is None:
        raise WaitlistError("not on the waitlist")
    remove_entry(connection, entry.entry_id)
    connection.commit()


def promote_next(connection: sqlite3.Connection, event_id: int) -> int | None:
    entry = next_entry(connection, event_id)
    if entry is None:
        return None
    connection.execute(
        "INSERT INTO bookings (event_id, user_id, created_at) VALUES (?, ?, ?)",
        (event_id, entry.user_id, datetime.now(timezone.utc).isoformat()),
    )
    remove_entry(connection, entry.entry_id)
    connection.commit()
    try:
        send_waitlist_promoted(entry.user_id, get_event(connection, event_id))
    except NotificationError:
        log.warning("promotion email for user %s not sent", entry.user_id)
    return entry.user_id
""")
    repo.append("notifications.py", r"""

def send_waitlist_joined(user_id: int, event: Event, position: int) -> None:
    send(user_id, f"You are number {position} on the waitlist for {event.title}")


def send_waitlist_promoted(user_id: int, event: Event) -> None:
    send(user_id, f"A seat opened up: you are now booked for {event.title}")
""")
    repo.write("booking/service.py", r"""import logging
import sqlite3
from datetime import datetime, timezone

from events.repository import get_event
from notifications import NotificationError, send_booking_confirmed
from waitlist.service import promote_next

log = logging.getLogger(__name__)


class BookingError(Exception):
    pass


class EventFull(BookingError):
    pass


def booked_count(connection: sqlite3.Connection, event_id: int) -> int:
    return connection.execute("SELECT COUNT(*) FROM bookings WHERE event_id = ?", (event_id,)).fetchone()[0]


def book(connection: sqlite3.Connection, event_id: int, user_id: int) -> int:
    event = get_event(connection, event_id)
    if event is None:
        raise BookingError("event not found")
    remaining = event.capacity - booked_count(connection, event_id)
    if remaining < 0:
        raise EventFull("event is full; join the waitlist")
    cursor = connection.execute(
        "INSERT INTO bookings (event_id, user_id, created_at) VALUES (?, ?, ?)",
        (event_id, user_id, datetime.now(timezone.utc).isoformat()),
    )
    connection.commit()
    try:
        send_booking_confirmed(user_id, event)
    except NotificationError:
        log.warning("booking confirmation for user %s not sent", user_id)
    return cursor.lastrowid


def cancel(connection: sqlite3.Connection, booking_id: int, user_id: int) -> int | None:
    row = connection.execute(
        "SELECT event_id, user_id FROM bookings WHERE booking_id = ?", (booking_id,)
    ).fetchone()
    if row is None or row["user_id"] != user_id:
        raise BookingError("booking not found")
    connection.execute("DELETE FROM bookings WHERE booking_id = ?", (booking_id,))
    connection.commit()
    return promote_next(connection, row["event_id"])
""")
    repo.write("booking/api.py", r"""import sqlite3

from booking.service import BookingError, EventFull, book, cancel
from waitlist.service import WaitlistError, join, leave


def post_booking(connection: sqlite3.Connection, event_id: int, user_id: int) -> tuple[int, dict]:
    try:
        booking_id = book(connection, event_id, user_id)
    except EventFull as error:
        return 409, {"error": str(error), "waitlist": f"/events/{event_id}/waitlist"}
    except BookingError as error:
        return 409, {"error": str(error)}
    return 201, {"bookingId": booking_id}


def delete_booking(connection: sqlite3.Connection, booking_id: int, user_id: int) -> tuple[int, dict]:
    try:
        cancel(connection, booking_id, user_id)
    except BookingError as error:
        return 404, {"error": str(error)}
    return 204, {}


def post_waitlist(connection: sqlite3.Connection, event_id: int, user_id: int) -> tuple[int, dict]:
    try:
        position = join(connection, event_id, user_id)
    except WaitlistError as error:
        return 409, {"error": str(error)}
    return 201, {"position": position}


def delete_waitlist(connection: sqlite3.Connection, event_id: int, user_id: int) -> tuple[int, dict]:
    try:
        leave(connection, event_id, user_id)
    except WaitlistError as error:
        return 404, {"error": str(error)}
    return 204, {}
""")
    repo.write("tests/test_waitlist.py", r"""import unittest

from booking.service import book, booked_count, cancel
from notifications import OUTBOX
from tests.support import database_with_event
from waitlist.service import WaitlistError, join, leave


class WaitlistTests(unittest.TestCase):
    def setUp(self):
        OUTBOX.clear()

    def test_join_returns_the_position(self):
        connection, event_id = database_with_event(capacity=1)
        self.assertEqual(join(connection, event_id, user_id=7), 1)

    def test_joining_twice_is_rejected(self):
        connection, event_id = database_with_event(capacity=1)
        join(connection, event_id, user_id=7)
        with self.assertRaises(WaitlistError):
            join(connection, event_id, user_id=7)

    def test_cancellation_books_the_waiting_user(self):
        connection, event_id = database_with_event(capacity=1)
        booking_id = book(connection, event_id, user_id=1)
        join(connection, event_id, user_id=7)
        self.assertEqual(cancel(connection, booking_id, user_id=1), 7)
        self.assertEqual(booked_count(connection, event_id), 1)
        self.assertIn((7, "A seat opened up: you are now booked for Pottery class"), OUTBOX)

    def test_leave_removes_the_entry(self):
        connection, event_id = database_with_event(capacity=1)
        join(connection, event_id, user_id=7)
        leave(connection, event_id, user_id=7)
        with self.assertRaises(WaitlistError):
            leave(connection, event_id, user_id=7)
""")
    repo.write("docs/booking.md", r"""# Booking

- `POST /events/{id}/bookings` books one seat for the caller and emails a confirmation. It returns 201 with the
  booking ID, or 409 when the event is full, with a link to the waitlist. An event is full when its bookings equal
  its capacity.
- `DELETE /bookings/{id}` cancels the caller's own booking and frees the seat. Another user's booking returns 404.

## Waitlist

- `POST /events/{id}/waitlist` adds the caller to the event's waitlist and returns their position, counted from 1.
  Booked users and users already waiting get 409.
- `DELETE /events/{id}/waitlist` removes the caller from the waitlist.
- The waitlist is first come, first served: when a booking is cancelled, the user who joined the waitlist earliest
  gets the seat at once and is emailed.
""")
