"""Reference SQLite storage adapter example.

A small, optional, database-neutral storage example built only with the Python
standard library ``sqlite3`` module. It implements the public
``StorageAdapter`` protocol (``save`` / ``load``) so integrators can see how a
canonical :class:`QuestionSet` is persisted to and read back from a real
database, round-trips deterministically, and remains valid through the project's
validation API.

This is a *reference example*, not the default storage backend. The core stays
database-neutral: nothing outside this module imports SQLite.

Duplicate-id behavior
---------------------
``save`` uses a single ``question_sets`` table keyed by ``id`` (the question set
id). Saving a set with an id that already exists **replaces** the previous row:
the canonical payload is preserved deterministically and a later
``save``/``load`` round-trip yields the newest payload. This is an explicit,
documented choice (upsert), matching the "preserve the canonical payload
deterministically" requirement. The code in ``save`` documents this so an
integrator deciding on their own policy can see where to change it.

Trust boundary
--------------
The passed-in payload is canonical ``QuestionSet`` data. The adapter stores the
JSON-serialised canonical form and the caller is responsible for validating
input before saving (see ``save``). Paths and ids are not used for filesystem
access; ``.db`` binary files are intentionally created only inside a caller-
supplied disposable location and must never be committed to Git.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from dq_questionbank.interfaces import StorageAdapter
from dq_questionbank.models import QuestionSet

SCHEMA = """
CREATE TABLE IF NOT EXISTS question_sets (
    id TEXT PRIMARY KEY,
    payload TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


class SqliteQuestionSetStorage(StorageAdapter):
    """Persist :class:`QuestionSet` payloads in a single SQLite table.

    ``path`` is the location of the database file. Use a disposable path (for
    example :class:`tempfile.TemporaryDirectory`) so no ``.db`` artifact is
    ever committed to Git.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as connection:
            connection.execute(SCHEMA)

    def save(self, question_set: QuestionSet) -> None:
        """Persist the canonical payload, replacing any existing row with the
        same id (upsert). This is the documented duplicate-id behavior.
        """
        payload = json.dumps(
            question_set.to_dict(), sort_keys=True, separators=(",", ":")
        )
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "INSERT INTO question_sets (id, payload) VALUES (?, ?) "
                "ON CONFLICT(id) DO UPDATE SET payload = excluded.payload, "
                "updated_at = CURRENT_TIMESTAMP",
                (question_set.id, payload),
            )

    def load(self, question_set_id: str) -> QuestionSet:
        """Load a stored question set by id, or raise ``KeyError`` if absent."""
        with sqlite3.connect(self.path) as connection:
            row = connection.execute(
                "SELECT payload FROM question_sets WHERE id = ?",
                (question_set_id,),
            ).fetchone()
        if row is None:
            raise KeyError(f"no question set stored under id {question_set_id!r}")
        return QuestionSet.from_dict(json.loads(row[0]))
