import { client } from "./intake.generated";

export class IntakeError extends Error {
  constructor(public status: number, text: string) { super(text); }
}
export const intake = client(async (path, method, body) => {
  const res = await fetch(path, {
    method, cache: "no-store", credentials: "same-origin",
    ...(method === "POST" ? {headers: {"Content-Type":"application/json"}, body: JSON.stringify(body)} : {}),
  });
  if (res.status === 401) {
    window.location.assign("/");
    throw new Error("Sign in again.");
  }
  const result = await res.json().catch(() => null);
  if (!res.ok || !result) throw new IntakeError(res.status,
    typeof result?.detail === "string" ? result.detail : "Could not confirm the request. Retry to check.");
  return result;
});
