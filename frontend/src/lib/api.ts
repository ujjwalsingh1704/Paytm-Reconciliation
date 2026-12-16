export type ApiErrorBody = { error?: { message?: string }; detail?: string };
export type Paginated<T> = { items: T[]; total: number; page: number; pageSize: number; hasMore: boolean };

export async function api<T>(path: string, token?: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    ...init,
    credentials: "same-origin",
    headers: {
      ...(init?.headers || {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  });
  const data = await response.json().catch(() => ({} as ApiErrorBody));
  if (!response.ok) {
    const error = data as ApiErrorBody;
    const message = error.error?.message || error.detail || "We couldn’t complete that request.";
    if (
      response.status === 401 &&
      typeof window !== "undefined" &&
      !path.startsWith("/auth/login") &&
      !path.startsWith("/auth/signup")
    ) {
      window.dispatchEvent(new CustomEvent("rupeetrace:session-expired", { detail: { message } }));
    }
    throw new Error(message);
  }
  return data as T;
}
