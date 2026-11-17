"use client";
import { useState } from "react";
import { Err } from "../components/Shell";
import { signIn, useLoad } from "../lib/api";

export default function SignIn() {
  const { data, error } = useLoad<any[]>("/dev/users");
  const [failed, setFailed] = useState("");
  const go = (sub: string) => signIn(sub).then((s) => (window.location.href = `/${s.role}`)).catch((e) => setFailed(e.message));
  return (
    <main>
      <h1>Hygieia</h1>
      <p className="lead">Development sign-in. Choose a synthetic user. Production sign-in uses the hospital's identity provider.</p>
      <Err>{failed || (error && "The backend is not reachable, or it is not running in development mode.")}</Err>
      {(["patient", "clinician", "ops"] as const).map((role) => (
        <section className="card" key={role}>
          <h2>{{ patient: "Patients", clinician: "Clinicians", ops: "Operations" }[role]}</h2>
          <div className="row">
            {data?.filter((u) => u.role === role).map((u) => (
              <button className="secondary" key={u.sub} onClick={() => go(u.sub)}>{u.name}</button>
            ))}
          </div>
        </section>
      ))}
    </main>
  );
}
