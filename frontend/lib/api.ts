const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// The token comes from the sign-in flow (not built yet, see docs/prd/04-fleet-platform.md).
export async function api<T>(path: string, token: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}`, ...init.headers },
  });
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return res.json();
}
