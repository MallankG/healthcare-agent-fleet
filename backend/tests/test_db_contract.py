"""One contract, both document stores. Memory always runs; Firestore runs when
an emulator is available:

    docker run -d --name fs -p 8085:8085 gcr.io/google.com/cloudsdktool/google-cloud-cli:emulators \\
        gcloud beta emulators firestore start --host-port=0.0.0.0:8085
    FIRESTORE_EMULATOR_HOST=localhost:8085 GOOGLE_CLOUD_PROJECT=demo-relay uv run --extra gcp pytest tests/test_db_contract.py
"""
import os
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.db import FirestoreDB, MemoryDB
from app.errors import Conflict

EMULATOR = os.environ.get("FIRESTORE_EMULATOR_HOST")
BACKENDS = [MemoryDB, pytest.param(FirestoreDB, marks=[pytest.mark.integration, pytest.mark.skipif(not EMULATOR, reason="no Firestore emulator")])]


@pytest.fixture(params=BACKENDS)
def store(request):
    s = request.param()
    s.clear()
    return s


def test_create_get_set(store):
    assert store.get("things", "a") is None
    assert store.create("things", "a", {"n": 1}) == {"n": 1, "id": "a"}
    assert store.get("things", "a") == {"n": 1, "id": "a"}
    with pytest.raises(Conflict):
        store.create("things", "a", {"n": 2})
    assert store.get("things", "a")["n"] == 1
    assert store.set("things", "a", {"n": 3})["n"] == 3


def test_delete(store):
    store.create("things", "a", {"n": 1})
    store.delete("things", "a")
    store.delete("things", "missing")  # deleting nothing is fine
    assert store.get("things", "a") is None


def test_returned_documents_are_copies(store):
    store.create("things", "a", {"tags": ["x"]})
    store.get("things", "a")["tags"].append("mutated")
    assert store.get("things", "a")["tags"] == ["x"]


def test_update_is_atomic_under_concurrency(store):
    store.create("counters", "c", {"n": 0})
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda _: store.update("counters", "c", lambda d: {**d, "n": d["n"] + 1}), range(40)))
    assert store.get("counters", "c")["n"] == 40


def test_update_missing_and_aborting(store):
    with pytest.raises(KeyError):
        store.update("things", "missing", lambda d: d)
    store.create("things", "a", {"n": 1})

    def abort(d):
        raise Conflict("no")

    with pytest.raises(Conflict):
        store.update("things", "a", abort)
    assert store.get("things", "a")["n"] == 1


def test_only_one_concurrent_create_wins(store):
    def attempt(i):
        try:
            store.create("locks", "one", {"winner": i})
            return 1
        except Conflict:
            return 0

    with ThreadPoolExecutor(8) as pool:
        assert sum(pool.map(attempt, range(16))) == 1


def test_query(store):
    store.create("reviews", "1", {"status": "pending", "role": "ops", "assignees": []})
    store.create("reviews", "2", {"status": "pending", "role": "clinician", "assignees": ["kim", "osei"]})
    store.create("reviews", "3", {"status": "approved", "role": "clinician", "assignees": ["kim"], "applied": False})
    ids = lambda docs: sorted(d["id"] for d in docs)
    assert ids(store.query("reviews")) == ["1", "2", "3"]
    assert ids(store.query("reviews", {"status": "pending"})) == ["1", "2"]
    assert ids(store.query("reviews", {"status": "pending", "role": "clinician"})) == ["2"]
    assert ids(store.query("reviews", contains=("assignees", "kim"))) == ["2", "3"]
    assert ids(store.query("reviews", {"status": "approved", "applied": False})) == ["3"]
    assert store.query("empty") == []
