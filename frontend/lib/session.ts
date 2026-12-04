const KEY = "safarai_session_id";
let fallbackSessionId: string | undefined;

export function getSessionId(): string {
  try {
    const existing = localStorage.getItem(KEY);
    if (existing) return existing;
    const id = crypto.randomUUID();
    localStorage.setItem(KEY, id);
    return id;
  } catch {
    fallbackSessionId ??= `anon-${Date.now()}`;
    return fallbackSessionId;
  }
}

export function resetSessionId(): string {
  const id = typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
    ? crypto.randomUUID()
    : `anon-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  try {
    localStorage.setItem(KEY, id);
  } catch {
    fallbackSessionId = id;
  }
  return id;
}
