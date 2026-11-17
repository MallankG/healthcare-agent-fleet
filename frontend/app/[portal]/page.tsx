import Link from "next/link";
import { notFound } from "next/navigation";
import { PORTALS } from "../portals";

export const dynamicParams = false;

export function generateStaticParams() {
  return Object.keys(PORTALS).map((portal) => ({ portal }));
}

export default async function Portal({ params }: { params: Promise<{ portal: string }> }) {
  const { portal } = await params;
  const p = PORTALS[portal as keyof typeof PORTALS];
  if (!p) notFound();
  return (
    <main>
      <p>
        <Link href="/">← Home</Link>
      </p>
      <h1>{p.title}</h1>
      <p>{p.scope}</p>
      <p>Not built yet.</p>
    </main>
  );
}
