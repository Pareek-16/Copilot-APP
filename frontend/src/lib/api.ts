const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

export function getStoredToken(): string | null {
  return localStorage.getItem("upi_copilot_token");
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem("upi_copilot_token", token);
  } else {
    localStorage.removeItem("upi_copilot_token");
  }
}

export async function apiRequest<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    const text = await res.text();
    try {
      const errBody = JSON.parse(text);
      msg = errBody.detail || errBody.message || msg;
    } catch {
      if (res.status >= 500 && !text.trim()) {
        msg =
          "Backend API is not reachable on port 8000. Start FastAPI with: cd backend && .venv\\Scripts\\python.exe -m uvicorn app.main:app --reload --port 8000";
      }
    }
    throw new Error(msg);
  }

  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/pdf")) {
    return (await res.blob()) as unknown as T;
  }
  return (await res.json()) as T;
}
