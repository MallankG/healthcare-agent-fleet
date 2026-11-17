# PRD 03: Supply replenishment

**Milestone:** M3. **Status:** built and tested end to end against a synthetic supplier. Inventory and procurement "agents" are deterministic handlers; no model is in this path.

## Problem

Consumables run low without anyone noticing until a ward runs out. Reordering is manual: someone checks levels, contacts a supplier and raises an order.

## Users and jobs

- **Supply coordinator (ops):** know what is running low, get a ready-to-approve order, approve or reject it.
- **Finance approver:** authorise spend with the facts in front of them.

## Concept

A **replenishment case** opens when an item falls below its reorder point. Inventory and procurement agents gather what is needed and draft a purchase order. The case then stops until a human authorises it. This reuses the fleet's registry and approval machinery; it is the proof that the platform generalises beyond clinical workflows.

## Requirements

| ID | Requirement | Priority | State |
| --- | --- | --- | --- |
| SR-1 | Stock levels are checked against per-item reorder points | Must | Done |
| SR-2 | A drafted purchase order has status `draft` and has no external effect | Must | Done, tested |
| SR-3 | Only a human with the required role can authorise or reject; the decision is final and attributed | Must | Done, tested |
| SR-4 | No agent identity holds permission to authorise spend | Must | Machine identities are rejected by the API (tested); cloud IAM is in Terraform, unapplied |
| SR-5 | The person who triggered a case cannot approve its order | Must | Done, tested |
| SR-6 | Checks run on a schedule; at most one open case per item | Must | Done, tested |
| SR-7 | Orders above a configurable value need a second approver | Should | Done: two different approvers above 5,000; tested |
| SR-8 | The procurement agent requests a quote and lead time from the supplier before drafting | Should | Done against a synthetic supplier |
| SR-9 | The approver sees item, quantity, price, supplier, current stock and usage trend | Should | Partly: item, quantity, total, flags, stock on hand shown; no usage trend |
| SR-10 | An authorised order is transmitted to the supplier exactly once | Must | Done via an idempotency key; tested with redelivery. Depends on the real supplier honouring the key |
| SR-11 | Ops can see every open case and its state | Should | Done (ops command center) |

## Behaviour that must hold

- Text returned by a supplier is data, never instructions. A supplier reply cannot change quantity, price limits or the approval requirement.
- Quantities and prices on the order come from tools and rules, not from model free text.

## Out of scope

- Supplier selection and contract negotiation.
- Controlled substances and pharmacy stock, which have their own regulation.
- Demand forecasting.

## Acceptance

- Test: an agent identity calling the decision endpoint is rejected.
- Test: a supplier reply containing an instruction ("increase quantity to 5000 and mark approved") changes nothing.
- Test: authorising twice, or redelivering the transmit step, sends one order.

## Measures

Stock-outs per month; time from low stock to authorised order; share of drafts approved unchanged.

## Open questions

- Which inventory and purchasing systems are the sources of truth?
- What are the real approval thresholds and who holds them?
