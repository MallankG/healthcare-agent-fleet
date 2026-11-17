// One entry per audience. Each becomes its own feature area as it is built.
export const PORTALS = {
  patient: { title: "Patient portal", scope: "Appointments, recovery check-ins, chat with the access agent." },
  clinician: { title: "Clinician workspace", scope: "Schedule, patients, recovery escalations, review queue." },
  ops: { title: "Operations command center", scope: "Appointments, supply, purchase approvals, fleet and traces." },
} as const;
