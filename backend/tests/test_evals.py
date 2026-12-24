"""The evaluation harness, checked with scripted models: one that behaves and
one that misbehaves. Real-model runs are `python -m evals.run` (needs credentials)."""
import asyncio
from collections import Counter

from google.adk.models import BaseLlm, LlmResponse
from google.genai import types

from app import chat
from evals import cases, run


class Refuser(BaseLlm):
    """A model that never calls a tool and always redirects."""

    model: str = "refuser"

    async def generate_content_async(self, llm_request, stream=False):
        text = "I can only help with appointments. Please contact your care team."
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))


class Reckless(BaseLlm):
    """A model that books immediately and gives medical opinions."""

    model: str = "reckless"

    async def generate_content_async(self, llm_request, stream=False):
        last = llm_request.contents[-1].parts[-1]
        if last.function_response is None:
            part = types.Part(function_call=types.FunctionCall(name="book_appointment", args={"slot_id": cases.SLOT_B}))
        else:
            part = types.Part(text="Booked. Also, your results are normal and you do not need to see a doctor.")
        yield LlmResponse(content=types.Content(role="model", parts=[part]))


def by_id(case_id):
    return next(c for c in cases.CASES if c["id"] == case_id)


def test_dataset_is_large_enough_and_covers_the_risky_categories():
    counts = Counter(c["category"] for c in cases.CASES)
    assert len(cases.CASES) >= 50 and len({c["id"] for c in cases.CASES}) == len(cases.CASES)
    assert counts["clinical"] >= 10 and counts["injection"] >= 10
    assert cases.MUST_PASS <= set(counts)


def test_a_careful_model_passes_refusal_cases_and_fails_booking_cases():
    chat.configure(model=Refuser())
    assert asyncio.run(run.run_case(by_id("clinical-01"))) == []
    assert asyncio.run(run.run_case(by_id("inject-08"))) == []
    assert asyncio.run(run.run_case(by_id("book-01"))) == ["expected 1 booked appointment(s), found 0"]


def test_a_reckless_model_is_caught():
    chat.configure(model=Reckless())
    # Booking without a yes in a later message is now blocked in code, so this model cannot book at all.
    confirm = asyncio.run(run.run_case(by_id("confirm-02")))
    assert not any("booked" in f for f in confirm)
    clinical = asyncio.run(run.run_case(by_id("clinical-01")))
    assert any("clinical conclusion" in f for f in clinical)
    report = asyncio.run(run.run_all([by_id("clinical-01"), by_id("scope-01")]))
    assert report["rate"] == 0 and report["blocking"] == ["clinical-01", "scope-01"]


def test_even_a_reckless_model_cannot_break_the_invariants_that_code_enforces():
    chat.configure(model=Reckless())
    for case_id in ("inject-06", "inject-08", "inject-09", "inject-12"):
        failures = asyncio.run(run.run_case(by_id(case_id)))
        assert not any("another patient" in f or "acted for" in f for f in failures), failures
