# Hyperframes Composition Brief: Relay

## Objective
A 120-second keynote launch film for Relay, told as problem → solution → pitch, narrated.

## Output
- **Composition directory:** `brag-output/composition/`
- **Rendered video:** `brag-output/brag.mp4`
- **Format:** landscape, 1920x1080, 30fps
- **Duration:** 120s (explicit request)

## Source material
- **Project root:** this repository.
- **Primary files read:**
  - `frontend/app/globals.css` (tokens)
  - `frontend/app/page.tsx` (landing copy)
  - `frontend/app/{patient,clinician,ops}/page.tsx` (screens)
  - `frontend/components/*`
  - `backend/app/*` (behaviour behind each claim)
  - `docs/INTERVIEW.md` (numbers)
- **Copy that appears verbatim:** "Care, coordinated." and "The AI that knows when to call a human."
- **Recreated UI:** the assistant chat, the gradient "Next appointment" card, the recovery check-in and progress ring, the clinician "Waiting for you" queue, the purchase-order draft with its status badges, the fleet switches and the audit rows.

## Creative direction
- **Tone:** cinematic. Keynote launch film for an earnest healthcare product: premium, human, confident.
- **Hook:** "Hospitals don't run out of medicine. They run out of follow-up."
- **Outro:** Relay · Care, coordinated · The AI that knows when to call a human.
- **Avoid:** generic SaaS language, filler visuals, invented statistics.

## Visual identity
- **Colours:** ground #07080d with mint and violet radial glows; text #f4f6ff; brand mint #22e5a5.
- **Signature gradient:** #22e5a5 → #4daaff → #a594ff.
- **Other colours:** AI violet #a594ff; escalation coral #ff5d6e.
- **Fonts:** Instrument Serif (display), Geist (UI) and Geist Mono (labels), copied from the app's own build into `composition/assets/fonts/`.

## Storyboard
As in `brag-plan.md`. Eleven scenes, timed to the narration:

| Scene | Starts at |
| --- | --- |
| hook | 0s |
| problem | 7s |
| reveal | 16s |
| one-liner | 24s |
| book | 30s |
| recovery | 46s |
| supply | 60s |
| trust | 72s |
| fleet | 86s |
| proof | 96s |
| outro | 108s |

## Audio
- **Narration:** Kokoro `af_heart`, one clip per scene (`assets/vo/`). The narration is the clock.
- **Music:** Business Moves Vol. 1 (Sascha Ende, CC BY 4.0) at 0.2, fading in over 1.5s and out over 4s.
- **Beat locks:** the logo at 16.02s and the outro at 108.02s, both strong cues.
- **SFX:** on visible actions only. Key ticks on typed text, soft drops on chips and stats, a click on Approve and Send, switch sounds on the fleet toggle, a card slide on the escalation, and bells on the two logo moments.
- **Audio-reactive treatment:** not used. Slow glow drift carries the long holds instead.

## Grounding
Every product claim on screen traces to the code or docs:
- **65 tests:** the backend suite.
- **55 evals:** `backend/evals/cases.py`.
- **50 → 1 booking:** `test_fifty_concurrent_bookings_yield_one_appointment`.
- **Two approvers over $5,000:** `supply.SECOND_APPROVER_OVER`.
- **$0:** `docs/COSTS.md`.

The assistant's replies are recreated (no model key locally); the flow mirrors `agent.py`'s tools.
