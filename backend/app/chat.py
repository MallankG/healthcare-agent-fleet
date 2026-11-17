"""Conversation with the Patient Access agent.

ponytail: tools are synchronous and run on the event loop, so one slow FHIR
call stalls other chats on this instance. Make the scheduling repository async
(or run tools in a thread) before chat sees real concurrency.
"""
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from . import agent, audit, capabilities, guard
from .errors import NotFound, RuleViolation

APP = "hygieia"
BLOCKED = "I can't help with that request. I can help you view, book, reschedule or cancel your appointments."
FAILED = "Sorry, something went wrong on my side. Please try again, or use the appointment pages in the portal."

_runner: Runner | None = None


def configure(model=None, session_service=None, memory_service=None, extra_tools=None) -> None:
    """Build the runner. Called lazily with defaults; tests call it with a scripted model."""
    global _runner
    # ponytail: in-memory sessions are lost on restart and not shared between
    # instances. Use VertexAiSessionService (see managed.py) once deployed.
    _runner = Runner(
        app_name=APP,
        agent=agent.build(model, extra_tools),
        session_service=session_service or InMemorySessionService(),
        memory_service=memory_service,
    )


async def turn(patient_id: str, message: str, session_id: str | None) -> dict:
    if not capabilities.enabled(f"agent:{agent.NAME}"):
        raise RuleViolation("the assistant is switched off; use the appointment pages instead")
    if _runner is None:
        from . import managed

        managed.configure_chat()
    sessions = _runner.session_service
    if session_id:
        # Looked up by (user, session): another patient's session ID is simply not found.
        session = await sessions.get_session(app_name=APP, user_id=patient_id, session_id=session_id)
        if session is None:
            raise NotFound(session_id)
    else:
        session = await sessions.create_session(app_name=APP, user_id=patient_id, state={"patient_id": patient_id})

    actor = f"agent:{agent.NAME}/{patient_id}"
    if not guard.allowed("user", message):
        audit.record(actor, "chat.blocked_input", f"sessions/{session.id}", ok=False, version=agent.VERSION)
        return {"session_id": session.id, "reply": BLOCKED}

    reply = ""
    try:
        async for event in _runner.run_async(
            user_id=patient_id,
            session_id=session.id,
            new_message=types.Content(role="user", parts=[types.Part(text=message)]),
        ):
            if event.is_final_response() and event.content and event.content.parts:
                reply = "".join(p.text or "" for p in event.content.parts)
    except Exception:
        # Never leak a stack trace or provider error to the patient.
        audit.record(actor, "chat.turn", f"sessions/{session.id}", ok=False, version=agent.VERSION)
        return {"session_id": session.id, "reply": FAILED}

    if not guard.allowed("model", reply):
        audit.record(actor, "chat.blocked_output", f"sessions/{session.id}", ok=False, version=agent.VERSION)
        return {"session_id": session.id, "reply": BLOCKED}
    if _runner.memory_service is not None:
        try:
            done = await sessions.get_session(app_name=APP, user_id=patient_id, session_id=session.id)
            await _runner.memory_service.add_session_to_memory(done)
        except Exception:
            pass  # memory is a convenience; a failure must not fail the turn
    audit.record(actor, "chat.turn", f"sessions/{session.id}", version=agent.VERSION)
    return {"session_id": session.id, "reply": reply or FAILED}
