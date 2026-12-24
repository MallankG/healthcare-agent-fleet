# PRD 02: Recovery episodes

**Milestone:** M2. **Status:** built and tested, including a simulated seven-day run and redelivery faults. Outreach reaches the portal inbox only. Rules are synthetic.

## Problem

After a procedure, patients go home and contact with the hospital drops. Warning signs are noticed late, follow-ups are missed, and clinicians have no view of who is struggling until the patient returns.

## Users and jobs

- **Patient:** be checked on, know what to do each day, reach someone when something changes.
- **Clinician:** be told about the few patients who need attention, with the reason, and not about the rest.

## Concept

A **recovery episode** starts at discharge and runs for a defined period (days to weeks) according to a plan for that procedure. It schedules check-ins, records answers, evaluates risk against fixed rules, tracks adherence, and escalates to a clinician. It ends by completing the plan, by clinician closure or by readmission.

## Requirements

| ID | Requirement | Priority | State |
| --- | --- | --- | --- |
| RE-1 | Staff can start an episode for a patient from a procedure-specific plan | Must | Done (clinician workspace) |
| RE-2 | The episode sends scheduled check-ins over the patient's chosen channel | Must | Done to the portal inbox; SMS/email/voice not started |
| RE-3 | A patient can submit a structured check-in (pain score, fever, plan-specific questions) | Must | Done: pain, fever, free-text note |
| RE-4 | Risk is evaluated by fixed, versioned rules approved by clinicians | Must | Done as versioned data; the seeded rules are synthetic and **not clinically approved** |
| RE-5 | An escalation creates a review visible only to clinicians, with the triggering data and reason | Must | Done, tested |
| RE-6 | A clinician records a decision; the system records who and when | Must | Done: who and when |
| RE-7 | An episode survives restarts and deploys and resumes on schedule | Must | Done: state in the store, driven by scheduler ticks; tested over a simulated 7 days |
| RE-8 | A missed check-in triggers a reminder, then an escalation after a defined number of misses | Must | Done, tested |
| RE-9 | Every step is idempotent: a redelivered message never sends a duplicate outreach or review | Must | Done, tested with redelivery and a mid-step crash |
| RE-10 | Escalations are routed to the patient's care team, not to all clinicians | Must | Done, tested |
| RE-11 | Unacknowledged escalations re-notify and then page a fallback after a set time | Must | Done: hourly re-notification, on-call after three; tested |
| RE-12 | The patient sees their recovery timeline and next step in the portal | Should | Backend done: every episode returns a day-by-day timeline (answered, missed, due, upcoming) and the next step; tested. Portal view done: the patient Recovery page shows the timeline and next step |
| RE-13 | Adherence (check-ins answered, tasks done) is tracked per episode | Should | Backend done: answered, missed, rate, escalations, last check-in and next step per episode, on patient, clinician-list and clinician-detail responses; tested. Shown on the patient Recovery page and in the clinician workspace |

## Behaviour that must hold

- The system never tells a patient a clinical conclusion ("you are fine", "this is an infection"). On escalation it says the care team has been notified.
- **Every outreach message carries emergency guidance**: if symptoms are severe, call emergency services. This system is not an emergency channel and must say so.
- Free-text from patients is stored for the clinician but does not drive risk rules until that is separately validated.
- Risk rules are data with a version and an approver, not code constants.

## Out of scope

- Model-based risk prediction.
- Medication changes or advice.
- Device or wearable data.

## Acceptance

- An episode with a seven-day plan runs end to end in a test environment with time accelerated, across at least one deploy, with no duplicate or missed step.
- Fault test: every handler killed mid-step and redelivered produces the same end state.
- Clinical sign-off recorded for each rule set before M4.

## Measures

Check-in response rate; escalations per 100 episodes; time from escalation to decision; share of escalations clinicians judge appropriate.

## Open questions

- Who is clinically accountable for the rules, and how are changes approved?
- What is the expected response time for an escalation, and who is the out-of-hours fallback?
- Which channels, and what consent is needed for each?
