// Thin fetch wrapper: adds the bearer token, turns API errors into readable messages.
export type Role = "owner" | "admin" | "salesman" | "production" | "auditor";
export interface User { id: number; username: string; full_name: string; role: Role }

const TOKEN_KEY = "ff_token";
const USER_KEY = "ff_user";

export const session = {
  get token() { return localStorage.getItem(TOKEN_KEY); },
  get user(): User | null {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as User) : null;
  },
  save(token: string, user: User) { localStorage.setItem(TOKEN_KEY, token); localStorage.setItem(USER_KEY, JSON.stringify(user)); },
  clear() { localStorage.removeItem(TOKEN_KEY); localStorage.removeItem(USER_KEY); },
};

export class ApiError extends Error {
  constructor(public status: number, message: string, public data?: unknown) { super(message); }
}

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  if (session.token) headers.Authorization = `Bearer ${session.token}`;
  let res: Response;
  try {
    res = await fetch(`/api${path}`, { method: opts.method ?? (opts.body ? "POST" : "GET"), headers,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined });
  } catch {
    throw new ApiError(0, "Network unavailable");
  }
  if (res.status === 401 && !path.startsWith("/auth/login")) {
    session.clear();
    window.location.href = "/login";
  }
  const text = await res.text();
  const data = text ? JSON.parse(text) : null;
  if (!res.ok) {
    const detail = data?.detail;
    const msg = typeof detail === "string" ? detail
      : Array.isArray(detail) ? detail.map((d: any) => `${d.loc?.slice(-1)[0]}: ${d.msg}`).join("; ")
      : `Request failed (${res.status})`;
    throw new ApiError(res.status, msg, data?.data);
  }
  return data as T;
}

/** Download (or open) a binary export such as a PDF or Excel file. */
export async function download(path: string, filename: string, open = false) {
  const res = await fetch(`/api${path}`, { headers: { Authorization: `Bearer ${session.token}` } });
  if (!res.ok) throw new ApiError(res.status, "Download failed");
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  if (open) { window.open(url, "_blank"); return; }
  const a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}
