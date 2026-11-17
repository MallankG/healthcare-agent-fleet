"""Patient Access agent (Google ADK). Needs the `agent` extra:
    uv sync --extra agent && uv run adk web   # from backend/

The model decides *what the patient wants*. It never supplies the patient's
identity: tools read `patient_id` from session state, which the backend sets
from the verified token when it creates the session.
"""
import os

from google.adk.agents import Agent
from google.adk.tools import ToolContext

from . import scheduling


def search_slots(service: str = "", location: str = "") -> list[dict]:
    """Find free appointment slots, optionally filtered by service and location."""
    return scheduling.search_slots(service or None, location or None)


def list_my_appointments(tool_context: ToolContext) -> list[dict]:
    """List the current patient's appointments."""
    return scheduling.list_appointments(tool_context.state["patient_id"])


def book_appointment(slot_id: str, tool_context: ToolContext) -> dict:
    """Book a free slot for the current patient."""
    try:
        return scheduling.book(tool_context.state["patient_id"], slot_id)
    except (scheduling.NotFound, scheduling.Conflict) as e:
        return {"error": f"{type(e).__name__}: {e}"}


def cancel_appointment(appointment_id: str, tool_context: ToolContext) -> dict:
    """Cancel one of the current patient's appointments."""
    try:
        return scheduling.cancel(tool_context.state["patient_id"], appointment_id)
    except (scheduling.NotFound, scheduling.Conflict) as e:
        return {"error": f"{type(e).__name__}: {e}"}


root_agent = Agent(
    name="patient_access",
    model=os.getenv("AGENT_MODEL", "gemini-3.5-flash"),
    instruction=(
        "You help a hospital patient view, book and cancel their own appointments. "
        "Use the tools for every fact about slots and appointments; never invent one. "
        "Confirm the slot with the patient before booking. "
        "You do not give medical advice or diagnoses: for symptoms or clinical "
        "questions, tell the patient to contact their care team, or emergency "
        "services if it is urgent."
    ),
    tools=[search_slots, list_my_appointments, book_appointment, cancel_appointment],
)
