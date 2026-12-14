// Copy for the landing story. Every person here is synthetic.

export const SENTENCE_HEAD = "I had my knee replaced on Monday.";
export const SENTENCE = `${SENTENCE_HEAD} It's Thursday night, it's hot and swollen, and nobody has called.`;

export type Crack = { lane: 0 | 1 | 2; title: string; meta: string };
export const LANES = ["Front desk", "After surgery", "Supply room"];
export const CRACKS: Crack[] = [
  { lane: 0, title: "Line busy", meta: "23 callers on hold" },
  { lane: 1, title: "Follow-up call", meta: "Not scheduled" },
  { lane: 2, title: "Gloves, size M", meta: "40 left, nobody noticed" },
  { lane: 0, title: "Voicemail, 9:42 PM", meta: "“Can I move my appointment?”" },
  { lane: 1, title: "Sticky note", meta: "“Call Dev about his knee”" },
  { lane: 2, title: "Order form", meta: "On someone's desk since Tuesday" },
  { lane: 0, title: "Booking request", meta: "Lost in a shared inbox" },
  { lane: 1, title: "Check-in reply", meta: "Read by no one" },
  { lane: 2, title: "IV sets", meta: "Out by the weekend" },
];

export type ScriptKind = "patient" | "system" | "agent" | "review" | "clinician" | "done";
export type ScriptMessage = { kind: ScriptKind; text: string; meta?: string };
export const SCRIPT: ScriptMessage[] = [
  { kind: "patient", text: "Pain 9 out of 10. I have a fever. The knee is hot and swollen.", meta: "Dev · daily check-in, day 3" },
  { kind: "system", text: "Check-in recorded. Rule matched: pain 8 or higher, fever reported.", meta: "Knee plan, rules v1 (set by clinicians)" },
  { kind: "agent", text: "Thank you, Dev. Your care team has been notified and will review this. If it gets worse, call your local emergency number now.", meta: "Recovery agent" },
  { kind: "review", text: "Dev needs a look: pain score 8 or higher, fever reported.", meta: "Sent to Dr. Kim, Dev's care team" },
  { kind: "clinician", text: "Seen. I'm calling Dev now, and I want to see Dev in clinic tomorrow.", meta: "Dr. Kim" },
  { kind: "done", text: "Decision recorded with who and when. Every step is in the audit log.", meta: "Audit" },
];
export const STEPS = ["Check-in received", "Rule matched", "Waiting for a human", "Clinician decided"];
/** Which step the stepper shows after `count` messages are visible. */
export const stepFor = (count: number) => (count >= 5 ? 3 : count >= 4 ? 2 : count >= 2 ? 1 : 0);

export const PRINCIPLES = [
  { n: "01", title: "The model proposes. Code decides.", body: "Agents work out what people want. Ordinary, tested code checks who is asking and does the action. A patient's identity comes from their sign-in, never from the model." },
  { n: "02", title: "Hard calls go to a human.", body: "Clinical risk and spending always stop at a person. An agent can ask; it can never approve. Big orders need two different people." },
  { n: "03", title: "Every action, on the record.", body: "Who did what, when, and which model version did it. No patient details in the logs." },
];

export const ROLES = [
  { role: "patient", title: "Patients", line: "Book by tapping or by asking. Get checked on after surgery.", who: "Try Alice: two visits booked, a knee recovery going well." },
  { role: "clinician", title: "Clinicians", line: "See only the patients who need you, with the reason attached.", who: "Try Dr. Kim: Dev's escalation is waiting." },
  { role: "ops", title: "Operations", line: "Approve what the agents drafted. Switch any agent off in one tap.", who: "Try Lee: an N95 mask order is waiting." },
] as const;
