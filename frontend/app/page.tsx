import Link from "next/link";
import { PORTALS } from "./portals";

export default function Home() {
  return (
    <main>
      <h1>Hygieia</h1>
      <p>Hospital agent fleet. Synthetic data only.</p>
      <ul>
        {Object.entries(PORTALS).map(([slug, p]) => (
          <li key={slug}>
            <Link href={`/${slug}`}>{p.title}</Link>
          </li>
        ))}
      </ul>
    </main>
  );
}
