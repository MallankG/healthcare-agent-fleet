# PRD 05: Billing review

**Milestone:** added after M3. **Status:** built, tested and live on the public demo. The checks are fixed rules, not a model; the price list and insurance plans are synthetic.

## Problem

Hospital bills carry errors: the same test charged twice, prices above the hospital's own list, a cancelled visit still billed, insurance never applied. Patients rarely spot them, and disputing one means phone calls and letters.

## Users and jobs

| User | Job |
| --- | --- |
| Patient | See what they owe and why, and get errors fixed without chasing anyone |
| Billing staff (ops role) | Review a ready-made dispute with the evidence attached, and decide |

## Concept

The billing agent checks every line of a bill against the hospital's price list, the visit record and the patient's insurance plan. If it finds errors it drafts a dispute (findings, possible saving, a letter) and requests a review. A person approves (the bill is corrected) or upholds it. The agent never changes a bill itself.

## Requirements

| ID | Requirement | Priority | State |
| --- | --- | --- | --- |
| BR-1 | A patient sees only their own bills: lines, insurance paid, adjustments and amount due | Must | Done, tested (other patients get 404, staff 403) |
| BR-2 | A check flags duplicates (same code and date), charges for cancelled visits, prices above the list, and insurance not applied; several reasons on one line add up | Must | Done, tested |
| BR-3 | A check with findings drafts a dispute and requests a review from billing staff; the bill does not change | Must | Done, tested |
| BR-4 | Approval applies the adjustments; upholding leaves the bill as it was; the patient is told either way, once | Must | Done, tested (idempotent message keys) |
| BR-5 | A bill can be checked once while open; a second check is refused | Must | Done (409) |
| BR-6 | The patient can ask the assistant to list or check bills; it never promises a refund | Should | Done: `list_my_bills`, `check_my_bill` tools; instruction forbids promising refunds |
| BR-7 | Every check records the rules version used | Must | Done (`billing-rules-1` in the audit log) |

## Out of scope

- Payments, payment plans and collections.
- Real insurance claims (837/835) and eligibility checks.
- A model reading free-text bills; the rules work on structured lines.

## Open questions

- Which billing system is the source of truth, and can it accept adjustments over an API?
- Should staff see a separate billing role instead of the ops role? (Shortcut today, marked `ponytail:` in `billing.py`.)
