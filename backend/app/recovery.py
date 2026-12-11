"""Recovery episodes: a follow-up plan that runs for days after a procedure.

State lives in the `episodes` collection. Progress is driven by `tick()` (Cloud
Scheduler) publishing one `episode.step` event per due episode. The system
never tells a patient a clinical conclusion: it records, applies the plan's
fixed rules, and hands anything that trips a rule to the care team.
"""
import uuid
from datetime import timedelta

from . import approvals, audit, clock, events, outreach
from .auth import Principal
from .capabilities import capability, dispatch
from .db import db
from .errors import Conflict, NotFound, RuleViolation

_OPS = {">=": lambda a, b: a >= b, "==": lambda a, b: a == b}


@capability("risk.evaluate", agent="risk")
def evaluate_risk(rules: list[dict], answers: dict) -> dict:
    """Fixed, versioned rules from the plan. Not a model judgement."""
    reasons = [r["reason"] for r in rules if r["field"] in answers and _OPS[r["op"]](answers[r["field"]], r["value"])]
    return {"escalate": bool(reasons), "reasons": reasons}


def care_team(patient_id: str) -> list[str]:
    team = db.get("care_teams", patient_id)
    return team["clinicians"] if team else []


def require_in_care(clinician: Principal, patient_id: str) -> None:
    if clinician.sub not in care_team(patient_id):
        raise NotFound(patient_id)  # do not confirm the patient exists


def my_patients(clinician: Principal) -> list[dict]:
    audit.record(clinician.actor, "patient.list", "care_teams")
    teams = db.query("care_teams", contains=("clinicians", clinician.sub))
    out = []
    for t in teams:
        checkins = db.query("checkins", {"patient_id": t["id"]})
        episodes = [{**e, "adherence": progress(e, checkins)["adherence"]} for e in db.query("episodes", {"patient_id": t["id"]})]
        out.append({"patient_id": t["id"], "episodes": episodes})
    return out


def active_episode(patient_id: str) -> dict | None:
    found = db.query("episodes", {"patient_id": patient_id, "status": "active"})
    return found[0] if found else None


def start_episode(clinician: Principal, patient_id: str, plan_id: str) -> dict:
    require_in_care(clinician, patient_id)
    plan = db.get("plans", plan_id)
    if plan is None:
        raise NotFound(plan_id)
    if active_episode(patient_id):
        raise Conflict("patient already has an active recovery episode")
    # Deterministic ID: a double-submitted form cannot create two episodes.
    episode_id = f"{patient_id}-{plan_id}-{clock.now():%Y%m%d}"
    episode = db.create(
        "episodes",
        episode_id,
        {
            "patient_id": patient_id,
            "plan_id": plan_id,
            "plan_version": plan["version"],
            "status": "active",
            "step": 0,
            "awaiting": False,
            "misses": 0,
            "next_due": clock.iso(),
            "started_by": clinician.sub,
            "started_at": clock.iso(),
        },
    )
    audit.record(clinician.actor, "episode.start", f"episodes/{episode_id}")
    return episode


def close_episode(clinician: Principal, episode_id: str) -> dict:
    episode = db.get("episodes", episode_id)
    if episode is None:
        raise NotFound(episode_id)
    require_in_care(clinician, episode["patient_id"])
    episode = db.update("episodes", episode_id, lambda e: {**e, "status": "closed", "closed_by": clinician.sub})
    audit.record(clinician.actor, "episode.close", f"episodes/{episode_id}")
    return episode


def progress(episode: dict, checkins: list[dict] | None = None) -> dict:
    """Day-by-day plan (timeline) and how well the patient is keeping up (adherence).

    Each check-in window opens at started_at + i x interval and lasts one interval.
    A window is answered if any check-in for this episode falls inside it.
    """
    plan = db.get("plans", episode["plan_id"]) or {}
    every = timedelta(hours=plan.get("interval_hours", 24))
    start = clock.parse(episode["started_at"])
    if checkins is None:
        checkins = db.query("checkins", {"episode_id": episode["id"]})
    mine = [c for c in checkins if c.get("episode_id") == episode["id"]]
    times = [clock.parse(c["at"]) for c in mine]
    now = clock.now()
    timeline = []
    for i in range(plan.get("checkins", 0)):
        opens, closes = start + i * every, start + (i + 1) * every
        answered = any(opens <= t < closes for t in times)
        if answered:
            status = "answered"
        elif closes <= now or episode["status"] != "active" and opens <= now:
            status = "missed"
        elif opens <= now:
            status = "due"
        else:
            status = "upcoming"
        timeline.append({"day": i + 1, "opens": opens.isoformat(), "status": status})
    past = [d for d in timeline if d["status"] in ("answered", "missed")]
    answered = sum(d["status"] == "answered" for d in timeline)
    nxt = next((d for d in timeline if d["status"] in ("due", "upcoming")), None)
    return {
        "timeline": timeline,
        "adherence": {
            "answered": answered,
            "missed": sum(d["status"] == "missed" for d in timeline),
            "total": len(timeline),
            "rate": round(answered / len(past), 2) if past else None,  # None until a window has closed
            "escalations": sum(bool(c.get("escalated")) for c in mine),
            "last_checkin_at": max((c["at"] for c in mine), default=None),
            "next": nxt,
        },
    }


def episode_view(patient_id: str, actor: str) -> dict:
    audit.record(actor, "episode.read", f"patients/{patient_id}")
    episodes = sorted(db.query("episodes", {"patient_id": patient_id}), key=lambda e: e["started_at"], reverse=True)
    checkins = sorted(db.query("checkins", {"patient_id": patient_id}), key=lambda c: c["at"], reverse=True)
    return {"episodes": [{**e, **progress(e, checkins)} for e in episodes], "checkins": checkins}


def tick() -> int:
    due = [e for e in db.query("episodes", {"status": "active"}) if clock.parse(e["next_due"]) <= clock.now()]
    for e in due:
        events.publish("episode.step", key=f"{e['id']}:{e['step']}", episode_id=e["id"], step=e["step"])
    return len(due)


@events.on("episode.step")
def _step(key: str, episode_id: str, step: int) -> None:
    episode = db.get("episodes", episode_id)
    if episode is None or episode["status"] != "active" or episode["step"] != step:
        return  # stale or redelivered after the step already advanced
    plan = db.get("plans", episode["plan_id"])
    patient_id = episode["patient_id"]
    misses = episode["misses"]
    done = step >= plan["checkins"]

    if episode["awaiting"]:  # the previous check-in was never answered
        misses += 1
        if misses >= plan["max_misses"]:
            _escalate(f"missed-{key}", patient_id, {"reasons": ["missed check-ins"], "misses": misses})
    if done:
        outreach.send(f"done-{key}", patient_id, "Your recovery follow-up plan has finished. Contact your care team if anything changes.")
    elif episode["awaiting"]:
        outreach.send(f"remind-{key}", patient_id, "Reminder: please complete your recovery check-in in the portal.")
    else:
        outreach.send(f"checkin-{key}", patient_id, "It is time for your recovery check-in. Open the portal to answer a few questions.")

    def advance(e: dict) -> dict:
        if e["step"] != step or e["status"] != "active":
            return e
        e["misses"] = misses
        if done:
            e["status"] = "completed"
        else:
            e["step"] = step + 1
            e["awaiting"] = True
            e["next_due"] = (clock.parse(e["next_due"]) + timedelta(hours=plan["interval_hours"])).isoformat()
        return e

    db.update("episodes", episode_id, advance)


def _escalate(review_id: str, patient_id: str, payload: dict) -> dict:
    team = care_team(patient_id)
    review = approvals.request_review(
        review_id,
        "recovery_escalation",
        "clinician",
        payload,
        requested_by="system",
        patient_id=patient_id,
        assignees=team,
    )
    for clinician in team or ["role:clinician"]:
        outreach.send(f"notify-{review_id}-{clinician}", clinician, "A recovery escalation is waiting in your review queue.", patient_facing=False)
    return review


def check_in(patient_id: str, answers: dict, actor: str) -> dict:
    episode = active_episode(patient_id)
    if episode is None:
        raise RuleViolation("you have no active recovery plan; contact your care team directly")
    plan = db.get("plans", episode["plan_id"])
    risk = dispatch("risk.evaluate", rules=plan["rules"], answers=answers)
    checkin_id = uuid.uuid4().hex
    db.create(
        "checkins",
        checkin_id,
        {
            "episode_id": episode["id"],
            "patient_id": patient_id,
            "at": clock.iso(),
            "answers": answers,
            "plan_version": plan["version"],
            "escalated": risk["escalate"],
        },
    )
    db.update("episodes", episode["id"], lambda e: {**e, "awaiting": False, "misses": 0})
    audit.record(actor, "checkin.submit", f"episodes/{episode['id']}")
    if risk["escalate"]:
        _escalate(f"risk-{checkin_id}", patient_id, {"answers": answers, "reasons": risk["reasons"], "plan_version": plan["version"]})
        message = "Thank you. Your care team has been notified and will review your check-in."
    else:
        message = "Thank you. Your check-in has been recorded."
    return {"escalated": risk["escalate"], "message": f"{message} {outreach.EMERGENCY}"}


def remind_overdue_reviews() -> int:
    """Re-notify on reviews past their deadline; after three reminders page on-call."""
    count = 0
    for review in db.query("reviews", {"status": "pending"}):
        if clock.parse(review["due_at"]) > clock.now():
            continue

        def bump(r: dict) -> dict:
            if r["status"] != "pending" or clock.parse(r["due_at"]) > clock.now():
                return r
            r["reminders"] += 1
            r["due_at"] = (clock.now() + timedelta(hours=1)).isoformat()
            return r

        updated = db.update("reviews", review["id"], bump)
        n = updated["reminders"]
        targets = ["oncall"] if n > 3 else (updated["assignees"] or [f"role:{updated['required_role']}"])
        for to in targets:
            outreach.send(f"overdue-{review['id']}-{n}-{to}", to, "A review is overdue and still waiting for a decision.", patient_facing=False)
        count += 1
    return count
