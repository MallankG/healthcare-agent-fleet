"""Chat sessions stored in the document store, so a conversation survives a
restart and works when each message lands on a different server instance
(Cloud Run scaling out, or serverless hosting). Free: it uses the same
Firestore (or in-memory) store as everything else.

Sessions are keyed by (app, patient, session id): looking one up with another
patient's id simply finds nothing.

ponytail: the whole session is one document, and Firestore caps a document at
1 MiB (roughly a few hundred chat turns). Trim old events or split them into a
subcollection before conversations get that long.
"""
import time
import uuid

from google.adk.events import Event
from google.adk.sessions import BaseSessionService, Session
from google.adk.sessions.base_session_service import ListSessionsResponse

from .db import db

COLLECTION = "chat_sessions"


def _key(app_name: str, user_id: str, session_id: str) -> str:
    return f"{app_name}:{user_id}:{session_id}"


def _save(session: Session) -> None:
    db.set(COLLECTION, _key(session.app_name, session.user_id, session.id),
           {"app_name": session.app_name, "user_id": session.user_id, "session": session.model_dump(mode="json")})


class StoredSessionService(BaseSessionService):
    async def create_session(self, *, app_name, user_id, state=None, session_id=None) -> Session:
        session = Session(id=session_id or uuid.uuid4().hex, app_name=app_name, user_id=user_id,
                          state=dict(state or {}), events=[], last_update_time=time.time())
        _save(session)
        return session

    async def get_session(self, *, app_name, user_id, session_id, config=None) -> Session | None:
        doc = db.get(COLLECTION, _key(app_name, user_id, session_id))
        if doc is None:
            return None
        session = Session.model_validate(doc["session"])
        if config is not None and getattr(config, "num_recent_events", None):
            session.events = session.events[-config.num_recent_events:]
        return session

    async def list_sessions(self, *, app_name, user_id=None) -> ListSessionsResponse:
        where = {"app_name": app_name, **({"user_id": user_id} if user_id else {})}
        sessions = []
        for doc in db.query(COLLECTION, where):
            s = Session.model_validate(doc["session"])
            s.events = []  # listing returns metadata only
            sessions.append(s)
        return ListSessionsResponse(sessions=sessions)

    async def delete_session(self, *, app_name, user_id, session_id) -> None:
        db.delete(COLLECTION, _key(app_name, user_id, session_id))

    async def append_event(self, session: Session, event: Event) -> Event:
        event = await super().append_event(session, event)
        if not event.partial:
            session.last_update_time = event.timestamp or time.time()
            _save(session)
        return event
