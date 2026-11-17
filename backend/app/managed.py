"""Wiring to the managed agent platform (Vertex AI Agent Engine sessions and
Memory Bank). Used only when AGENT_ENGINE_ID is set; otherwise chat runs with
in-process sessions and no cross-session memory.

UNVERIFIED: this path has never run against a real project.
"""
from . import chat, config


def configure_chat() -> None:
    if not config.AGENT_ENGINE_ID:
        chat.configure()
        return
    from google.adk.memory.vertex_ai_memory_bank_service import VertexAiMemoryBankService
    from google.adk.sessions import VertexAiSessionService
    from google.adk.tools import preload_memory

    common = dict(project=config.GCP_PROJECT, location=config.GCP_LOCATION, agent_engine_id=config.AGENT_ENGINE_ID)
    chat.configure(
        session_service=VertexAiSessionService(**common),
        # Memory is scoped by (app, user): one patient's memories are never
        # retrieved for another.
        memory_service=VertexAiMemoryBankService(**common),
        extra_tools=[preload_memory],
    )
