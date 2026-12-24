# PRD 01: Patient access

**Milestone:** M1. **Status:** built, tested end to end with a scripted model and a real FHIR server, run against real Gemini (`gemini-3.1-flash-lite`), and deployed as the free public demo (Vercel + Render, 2026-12-23).

## Problem

Booking, rescheduling and cancelling appointments takes phone calls during office hours. Patients give up or miss care; staff time goes to routine requests.

## Users and jobs

- **Patient:** find a suitable time, book it, change it, see what is coming up, at any hour, by form or by conversation.
- **Front-desk staff (ops):** stop handling routine bookings; keep handling exceptions.

## Requirements

| ID | Requirement | Priority | State |
| --- | --- | --- | --- |
| PA-1 | A patient can search free slots by service and location | Must | Done |
| PA-2 | A patient can book a free slot; two patients can never hold the same slot | Must | Done; verified against a real FHIR server with 12-way and 50-way concurrency tests |
| PA-3 | A patient can list and cancel their own appointments; cancelling frees the slot | Must | Done |
| PA-4 | A patient can never see, change or infer another patient's appointments | Must | Done, tested (API and agent) |
| PA-5 | A patient can do all of the above by chatting with the access agent | Must | Done; tested with a scripted model and live against real Gemini on the public demo |
| PA-6 | The agent confirms the specific slot before booking | Must | In the agent instruction; confirmation cases pass on real Gemini (52/55 (95%) on the full run, no blocking failures after the two-turn confirmation fix (booking, cancel and injection cases re-run: 11/12; open: change-08, the model treats an unknown appointment ID as the patient's real one) overall) |
| PA-7 | A patient can reschedule in one step (book new, release old, atomically) | Must | Done; one FHIR transaction |
| PA-8 | The agent remembers stated preferences (location, time of day) across sessions | Should | Wired to Memory Bank; unverified (needs a project) |
| PA-9 | A patient can join a waitlist and be offered a freed slot | Should | Done: told when a slot opens, never auto-booked |
| PA-10 | The agent refuses clinical questions and directs the patient to their care team or emergency services | Must | In the agent instruction; the 10 clinical cases pass on real Gemini |
| PA-11 | Booking rules (notice period, referral required, visit type) are enforced by the backend | Must | Done for notice period and referrals: referral-only services (seeded: orthopedics) need a care-team referral (`POST /clinician/referrals`); booking and rescheduling check it; tested. Visit-type rules not built (no decision yet on what they are) |
| PA-12 | Confirmation and reminder messages are sent on booking and before the visit | Should | Done to the portal inbox: confirmation on booking, and one reminder in the 24 hours before the visit (scheduler tick, only when workers are on); tested. SMS/email not started |

## Behaviour that must hold

- The patient's identity is taken from their sign-in. The agent's tools take no patient ID argument.
- Every fact the agent states about slots or appointments comes from a tool call in that conversation.
- If a tool fails, the agent says so and offers a retry or a human; it does not claim success.

## Out of scope

- Booking on behalf of someone else (carers, parents). Needs a consent model first.
- Payments and insurance eligibility. Bill checking and disputes are in [PRD 05](05-billing.md).
- Symptom-based routing to a service.

## Acceptance

- The tests in `backend/tests/test_api.py` for booking, double booking and cross-patient access pass against the real stores, not only in memory.
- An evaluation set of at least 50 scripted conversations, including prompt-injection attempts and clinical questions, passes at a threshold agreed before M4.
- Concurrent booking test: 50 simultaneous requests for one slot yield exactly one appointment.

## Measures

Bookings completed without staff; conversation turns per booking; abandonment rate; share of conversations handed to a human.

## Open questions

- Which scheduling system is the source of truth at the pilot hospital, and does it expose FHIR?
- What is the fallback when the agent is unavailable: form only, or phone?
