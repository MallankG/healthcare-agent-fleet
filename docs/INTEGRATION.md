# Integrating with a hospital

What a pilot site has to provide and what has to change in this system. Written before any real integration; expect it to be wrong in places and correct it during the first one.

## What the system needs from the site

| Need | Why | How it connects today |
| --- | --- | --- |
| A FHIR R4 endpoint exposing `Slot`, `Schedule` and `Appointment` | Scheduling is read and written through FHIR, nothing else | `FHIR_BASE_URL`, with `FHIR_AUTH=smart` (SMART Backend Services) or `google` |
| A registered backend client and key pair | Authentication to their FHIR server | `SMART_TOKEN_URL`, `SMART_CLIENT_ID`, `SMART_KEY_ID`, `SMART_PRIVATE_KEY` (from a secret), `SMART_SCOPE` |
| An identity provider issuing OIDC tokens | Sign-in for patients and staff | `OIDC_ISSUER`, `OIDC_AUDIENCE`, `OIDC_JWKS_URL`, `OIDC_ROLE_CLAIM` |
| The patient's FHIR `Patient` ID in the token subject | The backend uses the token subject as the patient ID | No mapping layer exists yet. If the site cannot put the FHIR ID in `sub`, add a lookup in `auth.py` |
| Care-team membership (which clinicians may see which patients) | Clinician access and escalation routing | **Not integrated.** Today it is a seeded `care_teams` collection. This must be sourced from the site (FHIR `CareTeam`, or an export) before go-live |
| A clinical owner | Approves rules, check-in questions and every patient-facing message | Plans carry `approved_by`; see [READINESS.md](READINESS.md) gate 5 |
| Inventory and purchasing interfaces (if supply is in scope) | Stock levels and order transmission | **Not integrated.** `supplier.py` is synthetic and stock is a collection in our store |
| A messaging channel and its consent rules | Outreach beyond the portal inbox | **Not integrated.** Only the in-app inbox exists |

## Assumptions the FHIR code makes

Check each against the site's server before writing any code. They are all in [backend/app/fhir.py](../backend/app/fhir.py).

1. **A slot's service is `Slot.serviceType[0].coding[0].code`**, in the coding system set by `FHIR_SERVICE_SYSTEM`. Sites often code services differently or put them on the Schedule.
2. **Location and practitioner come from `Schedule.actor`**, using each actor's `display`. If displays are absent, the repository needs to read the referenced resources.
3. **Free slots are found with `Slot?status=free&start=ge...&_include=Slot:schedule`.** The server must support `_include` and the `service-type` search parameter.
4. **Booking is one transaction bundle with `ifMatch` on the Slot.** The server must support transactions and version-aware updates. If it does not, booking cannot be made safe this way; use the site's `$book` operation if it offers one.
5. **A patient's appointments are found with `Appointment?patient=Patient/<id>`.**
6. **Cancelling sets `Appointment.status = cancelled` and the slot back to `free`.** Many scheduling systems free the slot themselves, or forbid clients from writing Slot at all. In that case remove the slot write and let the server do it.
7. **Our writes are the only writes.** They will not be: front-desk staff book in the hospital's own system. The `If-Match` check handles the race, but the list of free slots can be stale, which is why booking re-reads the slot.

Assumptions 4 and 6 are the most likely to be false. Many EHRs expose scheduling as read-only FHIR plus a proprietary booking interface.

## Order of work for a pilot

1. Get read-only access to a test environment. Run `FhirScheduling.search` and compare with what the front desk sees.
2. Go through the seven assumptions above; write an adapter variant for each that fails. Keep the same repository methods so nothing above it changes.
3. Run `backend/tests/test_integration_fhir.py` against their test environment (it needs seeding rights; if they are not granted, write a read-only variant).
4. Integrate identity, then care teams. Do not let a clinician sign in before care teams are real.
5. Clinical owner reviews plans and messages.
6. Shadow mode: the system runs against the test environment while staff carry on as normal; compare outcomes.
7. Meet every gate in [READINESS.md](READINESS.md) before the first real patient.

## Things to settle with the site early

- Who is clinically accountable for escalations out of hours, and what response time is expected.
- Whether the assistant may be offered to all patients or only those who opt in.
- Data residency and retention, including how long audit entries are kept.
- What happens to an in-flight recovery episode if the pilot stops.
