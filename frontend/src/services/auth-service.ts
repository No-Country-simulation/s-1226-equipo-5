import type { BackendSession, BackendUser, LoginCredentials } from "@/types/auth";
import { ApiError, apiRequest } from "./api-client";

const sessionKey = "ai-financial:api-session";
const authPath = "/api/v1/auth";

function post(path: string, payload: object) {
  return apiRequest(`${authPath}/${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function signIn(credentials: LoginCredentials) {
  const response = await post("login", credentials);
  try {
    const value = await response.json() as { access_token?: unknown; token_type?: unknown; user?: Partial<BackendUser> };
    const user = value.user;
    if (typeof value.access_token !== "string" || value.token_type !== "bearer" || !user ||
      !Number.isSafeInteger(user.id) || typeof user.email !== "string" || user.is_active !== true ||
      (user.role !== "Administrador financiero" && user.role !== "Analista de operaciones")) {
      throw new ApiError("response");
    }
    // Expiration is for client navigation. FastAPI validates the token and role for API requests.
    const part = value.access_token.split(".")[1];
    const { exp } = JSON.parse(atob(part.replace(/-/g, "+").replace(/_/g, "/"))) as { exp?: number };
    if (typeof exp !== "number" || !Number.isSafeInteger(exp) || exp * 1000 <= Date.now()) throw new ApiError("response");
    const session: BackendSession = { token: value.access_token, user: user as BackendUser, expiresAt: exp * 1000 };
    sessionStorage.setItem(sessionKey, JSON.stringify(session));
  } catch {
    throw new ApiError("response");
  }
}

export function readSession(): BackendSession | null {
  try {
    const stored = JSON.parse(sessionStorage.getItem(sessionKey) ?? "null") as BackendSession | null;
    if (stored && stored.expiresAt > Date.now()) return stored;
    clearSession();
  } catch { return null; }
  return null;
}

export function clearSession() {
  sessionStorage.removeItem(sessionKey);
}

export const registerAccount = (email: string, password: string, fullName: string) => post("register", { email, password, full_name: fullName });
export const requestRecovery = (email: string) => post("forgot-password", { email });
export const resetAccountPassword = (token: string, password: string) => post("reset-password", { token, new_password: password });
