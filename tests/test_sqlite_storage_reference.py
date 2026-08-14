from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from dq_questionbank.interfaces import StorageAdapter
from dq_questionbank.models import QuestionSet
from dq_questionbank.validation import validate_question_set, validate_with_schema

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_PATH = ROOT / "examples" / "sample_questions.json"
EXAMPLE_PATH = ROOT / "examples" / "sqlite_storage_reference.py"


def load_reference() -> Any:
    """Import the reference storage module from its examples/ path."""
    spec = importlib.util.spec_from_file_location(
        "sqlite_storage_reference", EXAMPLE_PATH
    )
    if spec is None or spec.loader is None:  # pragma: no cover - fixture invariant
        raise AssertionError("could not build a module spec for the reference example")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_sample() -> QuestionSet:
    return QuestionSet.from_dict(json.loads(SAMPLE_PATH.read_text(encoding="utf-8")))


class SqliteReferenceStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.db_path = Path(self._tmp.name) / "ref.db"
        self.module = load_reference()
        self.storage_class = self.module.SqliteQuestionSetStorage

    def test_implements_storage_adapter_protocol(self) -> None:
        storage = self.storage_class(self.db_path)
        self.assertIsInstance(storage, StorageAdapter)

    def test_save_then_load_round_trip_is_equal_and_valid(self) -> None:
        storage = self.storage_class(self.db_path)
        original = load_sample()
        storage.save(original)

        loaded = storage.load(original.id)

        # Canonical payload is preserved deterministically.
        self.assertEqual(loaded.to_dict(), original.to_dict())
        # The stored set still validates through the existing validation API.
        self.assertEqual(validate_question_set(loaded), [])
        self.assertEqual(validate_with_schema(loaded.to_dict()), [])

    def test_repeated_save_is_deterministic(self) -> None:
        storage = self.storage_class(self.db_path)
        original = load_sample()
        storage.save(original)
        storage.save(original)

        loaded = storage.load(original.id)
        self.assertEqual(loaded.to_dict(), original.to_dict())

    def test_save_replaces_existing_id(self) -> None:
        storage = self.storage_class(self.db_path)
        original = load_sample()
        storage.save(original)

        # Same id, different title -> upsert replaces the stored payload.
        replacement = QuestionSet(
            id=original.id,
            title="Renamed Sample Questions",
            questions=original.questions,
        )
        storage.save(replacement)

        loaded = storage.load(original.id)
        self.assertEqual(loaded.title, "Renamed Sample Questions")
        self.assertEqual(loaded.to_dict(), replacement.to_dict())

    def test_load_missing_id_raises_key_error(self) -> None:
        storage = self.storage_class(self.db_path)
        with self.assertRaises(KeyError):
            storage.load("does-not-exist")


if __name__ == "__main__":
    unittest.main()
