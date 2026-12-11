"""Document store. Every operation touches one document and is atomic, so
uniqueness and idempotency come from deterministic IDs + `create`."""
import copy
import random
import threading
import time
from collections import defaultdict
from collections.abc import Callable

from . import config
from .errors import Conflict


class MemoryDB:
    def __init__(self) -> None:
        self._data: dict[str, dict[str, dict]] = defaultdict(dict)
        self._lock = threading.RLock()

    def get(self, coll: str, id: str) -> dict | None:
        with self._lock:
            return copy.deepcopy(self._data[coll].get(id))

    def create(self, coll: str, id: str, doc: dict) -> dict:
        with self._lock:
            if id in self._data[coll]:
                raise Conflict(f"{coll}/{id} exists")
            self._data[coll][id] = copy.deepcopy({**doc, "id": id})
            return self.get(coll, id)

    def set(self, coll: str, id: str, doc: dict) -> dict:
        with self._lock:
            self._data[coll][id] = copy.deepcopy({**doc, "id": id})
            return self.get(coll, id)

    def update(self, coll: str, id: str, fn: Callable[[dict], dict]) -> dict:
        """Atomic read-modify-write. `fn` may raise to abort."""
        with self._lock:
            doc = self.get(coll, id)
            if doc is None:
                raise KeyError(f"{coll}/{id}")
            self._data[coll][id] = copy.deepcopy(fn(doc))
            return self.get(coll, id)

    def delete(self, coll: str, id: str) -> None:
        with self._lock:
            self._data[coll].pop(id, None)

    def query(self, coll: str, where: dict | None = None, contains: tuple[str, str] | None = None) -> list[dict]:
        with self._lock:
            out = []
            for doc in self._data[coll].values():
                if any(doc.get(k) != v for k, v in (where or {}).items()):
                    continue
                if contains and contains[1] not in doc.get(contains[0], []):
                    continue
                out.append(copy.deepcopy(doc))
            return out

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


class FirestoreDB:
    def __init__(self) -> None:
        from google.cloud import firestore  # needs the `gcp` extra

        self._fs = firestore
        self._client = firestore.Client()
        # Transactions on one hot document thrash when many threads in this
        # process contend (each waits on the others' locks until they time
        # out). Queue them locally; Firestore still arbitrates between instances.
        # ponytail: 64 striped locks, so writes to different documents rarely wait on
        # each other; same-document writers still queue. Raise the count if hot.
        self._locks = [threading.Lock() for _ in range(64)]

    @staticmethod
    def _retry(op: Callable[[], dict]) -> dict:
        """Firestore aborts writes that contend for the same document. Nothing
        was committed, so retrying is safe; back off so the contenders spread out."""
        from google.api_core.exceptions import Aborted

        for attempt in range(8):
            try:
                return op()
            except (Aborted, ValueError) as e:
                # The client's own transaction retry gives up with a ValueError.
                gave_up = isinstance(e, ValueError) and "Failed to commit transaction" in str(e)
                if attempt == 7 or not (isinstance(e, Aborted) or gave_up):
                    raise
                time.sleep(random.uniform(0, 0.05 * 2**attempt))
        raise AssertionError("unreachable")

    def _ref(self, coll: str, id: str):
        return self._client.collection(coll).document(id)

    def get(self, coll: str, id: str) -> dict | None:
        snap = self._ref(coll, id).get()
        return snap.to_dict() if snap.exists else None

    def create(self, coll: str, id: str, doc: dict) -> dict:
        from google.api_core.exceptions import AlreadyExists

        doc = {**doc, "id": id}
        try:
            self._retry(lambda: self._ref(coll, id).create(doc))
        except AlreadyExists:
            raise Conflict(f"{coll}/{id} exists")
        return doc

    def set(self, coll: str, id: str, doc: dict) -> dict:
        doc = {**doc, "id": id}
        self._ref(coll, id).set(doc)
        return doc

    def update(self, coll: str, id: str, fn: Callable[[dict], dict]) -> dict:
        ref = self._ref(coll, id)

        @self._fs.transactional
        def run(txn):
            snap = ref.get(transaction=txn)
            if not snap.exists:
                raise KeyError(f"{coll}/{id}")
            new = fn(snap.to_dict())
            txn.set(ref, new)
            return new

        with self._locks[hash((coll, id)) % len(self._locks)]:
            return self._retry(lambda: run(self._client.transaction()))

    def delete(self, coll: str, id: str) -> None:
        self._retry(lambda: self._ref(coll, id).delete())

    def query(self, coll: str, where: dict | None = None, contains: tuple[str, str] | None = None) -> list[dict]:
        from google.cloud.firestore_v1.base_query import FieldFilter

        q = self._client.collection(coll)
        for k, v in (where or {}).items():
            q = q.where(filter=FieldFilter(k, "==", v))
        if contains:
            q = q.where(filter=FieldFilter(contains[0], "array_contains", contains[1]))
        return [s.to_dict() for s in q.stream()]

    def clear(self) -> None:  # emulator/tests only
        for coll in self._client.collections():
            for doc in coll.list_documents():
                doc.delete()


db = MemoryDB() if config.DB_BACKEND == "memory" else FirestoreDB()
