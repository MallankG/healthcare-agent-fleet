# Prompt for the Hygieia demo video

Paste this to Claude Code in this repo to produce the 120-second launch film. It is written for the `/brag` skill with voiceover on; [brag-plan.md](brag-plan.md) beside it holds the full storyboard and script it refers to.

---

```text
/brag --voice --duration 120 --tone cinematic --format landscape

Make a 120-second keynote launch film for Hygieia, the app in this repo.
Follow brag-output/brag-plan.md exactly: it is the approved storyboard,
voiceover script, timing, music and visual identity. Do not re-plan.

Story: three acts.
1. Problem (0–16s): quiet, dark, serif kinetic type. "Hospitals don't run out
   of medicine. They run out of follow-up."
2. Solution (16–96s): brand reveal on the 16.0s strong cue, then the real
   product. Recreate the actual redesigned UI from frontend/app and
   frontend/components (globals.css tokens, Instrument Serif + Geist + Geist
   Mono): the assistant booking a slot, the recovery check-in escalating to
   the clinician queue, a drafted purchase order approved by a different
   person, a prompt-injection attempt refused, audit rows, fleet toggles,
   and a three-portal montage.
3. Pitch (96–120s): proof numbers (65 tests, 55 adversarial evals, 50
   patients/1 slot/1 booking, $0 to run), then "Hygieia · Care, coordinated ·
   The AI that knows when to call a human."

Rules:
- Synthetic people only (Alice, Bob, Dev, Dr. Kim, Lee, Mora). No URLs, keys
  or real data.
- Every line holds long enough to read; motion is fast, text is not.
- Music: bundled "Business Moves Vol. 1", trimmed to 120s, ducked under the
  voice, swell at 96–108s, fade 116–120s. Sparse, motion-matched SFX; no
  alarm sounds under clinical moments.
- Voice: one calm, warm narrator (Kokoro). Use the script in the plan.
- Output: brag-output/brag.mp4, brag.jpg poster baked as frame 0,
  share-copy.txt with the music credit.
```

---

## Why this prompt works
- **It removes guesswork.** The skill would otherwise cap a video at 25 seconds and invent its own angle. The flags and the plan pin length, tone and story.
- **It points at the real UI.** The video recreates the actual screens from source, so it's crisp at 1080p and matches the app exactly.
- **It states the constraints that keep it shareable.** Synthetic people only, readable text, music under the voice.
