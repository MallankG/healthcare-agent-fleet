"""FhirScheduling against a real FHIR R4 server.

    docker run -d --name hapi -p 8080:8080 hapiproject/hapi:latest
    FHIR_IT_URL=http://localhost:8080/fhir uv run pytest -m integration
"""
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest

from app import seed
from app.errors import Conflict, NotFound
from app.fhir import FhirScheduling

URL = os.environ.get("FHIR_IT_URL")
pytestmark = [pytest.mark.integration, pytest.mark.skipif(not URL, reason="FHIR_IT_URL not set")]


@pytest.fixture(scope="module")
def repo():
    r = FhirScheduling(URL)
    assert seed.fhir(r._http) > 100
    assert seed.fhir(r._http) > 100  # seeding is re-runnable
    return r


def free(repo, **kw):
    return repo.search(kw.get("service"), kw.get("location"), datetime.now(timezone.utc))


def test_search_filters_by_service_and_location(repo):
    cardio_main = free(repo, service="cardiology", location="Main Clinic")
    assert cardio_main and all(s["service"] == "cardiology" and s["location"] == "Main Clinic" for s in cardio_main)
    assert all(s["practitioner"] for s in cardio_main)
    assert len(free(repo)) >= len(cardio_main)
    assert free(repo, service="no-such-service") == []


def test_book_cancel_and_list(repo):
    slot = free(repo, service="dermatology")[0]
    appt = repo.book("pat-alice", slot["id"])
    assert appt["patient_id"] == "pat-alice" and appt["slot_id"] == slot["id"] and appt["status"] == "booked"
    assert appt["location"] == "East Pavilion" and appt["service"] == "dermatology"
    assert repo.get_slot(slot["id"])["status"] == "busy"
    assert slot["id"] not in [s["id"] for s in free(repo, service="dermatology")]
    assert appt["id"] in [a["id"] for a in repo.list_appointments("pat-alice")]
    assert appt["id"] not in [a["id"] for a in repo.list_appointments("pat-bob")]
    with pytest.raises(Conflict):
        repo.book("pat-bob", slot["id"])
    assert repo.cancel(appt["id"])["status"] == "cancelled"
    assert repo.get_slot(slot["id"])["status"] == "free"


def test_missing_resources(repo):
    assert repo.get_slot("nope") is None and repo.get_appointment("nope") is None
    with pytest.raises(NotFound):
        repo.book("pat-alice", "nope")


def test_concurrent_bookings_yield_exactly_one_appointment(repo):
    slot = free(repo, service="orthopedics")[0]

    def attempt(i):
        try:
            return repo.book(f"pat-{['alice', 'bob', 'carol', 'dev'][i % 4]}", slot["id"])["id"]
        except Conflict:
            return None

    with ThreadPoolExecutor(12) as pool:
        won = [r for r in pool.map(attempt, range(12)) if r]
    assert len(won) == 1
    repo.cancel(won[0])


def test_stale_version_is_rejected_by_the_server(repo):
    """The guarantee must come from If-Match, not from our pre-check."""
    slot = free(repo, service="physiotherapy")[0]
    stale = repo._read(f"Slot/{slot['id']}")
    winner = repo.book("pat-alice", slot["id"])
    sched = repo._read(stale["schedule"]["reference"])
    with pytest.raises(Conflict):
        repo._transaction([repo._put(stale, status="busy"), repo._post_appt("pat-bob", stale, sched)])
    assert [a["id"] for a in repo.list_appointments("pat-bob") if a["slot_id"] == slot["id"]] == []
    repo.cancel(winner["id"])


def test_reschedule_is_atomic(repo):
    a, b = free(repo, service="general-medicine")[:2]
    appt = repo.book("pat-carol", a["id"])
    blocker = repo.book("pat-dev", b["id"])
    with pytest.raises(Conflict):
        repo.reschedule(appt["id"], b["id"])
    assert repo.get_appointment(appt["id"])["status"] == "booked" and repo.get_slot(a["id"])["status"] == "busy"
    repo.cancel(blocker["id"])
    moved = repo.reschedule(appt["id"], b["id"])
    assert moved["slot_id"] == b["id"] and moved["patient_id"] == "pat-carol"
    assert repo.get_appointment(appt["id"])["status"] == "cancelled" and repo.get_slot(a["id"])["status"] == "free"
    repo.cancel(moved["id"])


def test_upcoming_lists_booked_appointments_in_a_window(repo):
    slot = free(repo, service="cardiology")[0]
    appt = repo.book("pat-dev", slot["id"])
    start = datetime.fromisoformat(slot["start"])
    inside = repo.upcoming(start - timedelta(hours=1), start + timedelta(hours=1))
    assert appt["id"] in [a["id"] for a in inside]
    assert appt["id"] not in [a["id"] for a in repo.upcoming(start + timedelta(hours=1), start + timedelta(hours=3))]
    repo.cancel(appt["id"])
    assert appt["id"] not in [a["id"] for a in repo.upcoming(start - timedelta(hours=1), start + timedelta(hours=1))]
