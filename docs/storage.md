# Storage: the SQLite reference example

DQ QuestionBank Core is **database-neutral**. The public
`StorageAdapter` protocol (in `src/dq_questionbank/interfaces.py`) describes
how a question set can be persisted and loaded, but the core does not ship a
default database backend. Integrators bring their own storage.

To make the adapter contract concrete and easy to verify, this repository ships
a small, optional reference implementation built only with the Python standard
library's `sqlite3` module:

```
examples/sqlite_storage_reference.py
```

Nothing else in the package imports SQLite; the reference adapter is an
*example*, not the default storage backend.

## Workflow

1. Load a canonical question set, e.g. from the synthetic fixture:

   ```bash
   python -c "from dq_questionbank.models import QuestionSet; import json, pathlib; \
   print(QuestionSet.from_dict(json.loads(pathlib.Path('examples/sample_questions.json').read_text())))"
   ```

2. Save it and load it back through the adapter. The example requires a
   disposable database path (for example `tempfile.TemporaryDirectory`) so no
   binary `.db` file is ever committed to Git:

   ```python
   import json, tempfile
   from pathlib import Path
   from dq_questionbank.models import QuestionSet
   from examples.sqlite_storage_reference import SqliteQuestionSetStorage

   payload = json.loads(Path("examples/sample_questions.json").read_text())
   question_set = QuestionSet.from_dict(payload)

   with tempfile.TemporaryDirectory() as tmp:
       storage = SqliteQuestionSetStorage(Path(tmp) / "ref.db")
       storage.save(question_set)
       loaded = storage.load(question_set.id)
   ```

3. The stored set can be run through the existing validation API to confirm the
   round-trip is intact:

   ```python
   from dq_questionbank.validation import validate_question_set
   assert validate_question_set(loaded) == []
   ```

## Duplicate-id / update behavior

`save` uses a single `question_sets` table keyed by the question-set `id` and
performs an **upsert**: saving a set whose `id` already exists replaces the
previous row. A repeated `save`/`load` round-trip therefore always returns the
newest canonical payload deterministically. If an integrator wants a different
policy (for example reject-on-existing or version-per-save), that is a single
change inside `save`, and the example documents the line to adjust.

## Trust boundary

The adapter stores the JSON-serialised canonical form of the question set. It
does not follow paths or ids for filesystem access, and it makes no network
calls. Input validation is the caller's responsibility: validate before saving
(`validate_question_set`) and treat validation as security-relevant whenever the
payload is not fully trusted. The database file must live in a disposable,
never-committed location.

## Tests

`tests/test_sqlite_storage_reference.py` covers the reference adapter:

- the adapter satisfies the `StorageAdapter` protocol;
- save-then-load round-trip equals the canonical input and still validates;
- repeated save is deterministic;
- saving an existing id replaces the stored payload;
- loading a missing id raises `KeyError`.

All tests use `tempfile.TemporaryDirectory`, so no `.db` artifact is produced or
committed. Run them with the rest of the suite (`python -m unittest discover -s
tests -v`) or on their own.
