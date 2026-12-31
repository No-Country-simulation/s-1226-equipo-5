import type { BackendProfile, BackendSession, BackendUser, LoginCredentials } from "@/types/auth";
import { ApiError, apiRequest } from "./api-client";

const sessionKey = "ai-financial:api-session";
const authPath = "/api/v1/auth";

function activeUser(value: unknown): value is BackendUser {
  if (!value || typeof value !== "object") return false;
  const user = value as Partial<BackendUser>;
  return Number.isSafeInteger(user.id) && typeof user.email === "string" && user.is_active === true &&
    (user.role === "Administrador financiero" || user.role === "Analista de operaciones");
}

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
    if (typeof value.access_token !== "string" || value.token_type !== "bearer" || !activeUser(user)) {
      throw new ApiError("response");
    }
    // Expiration is for client navigation. FastAPI validates the token and role for API requests.
    const part = value.access_token.split(".")[1];
    const { exp } = JSON.parse(atob(part.replace(/-/g, "+").replace(/_/g, "/"))) as { exp?: number };
    if (typeof exp !== "number" || !Number.isSafeInteger(exp) || exp * 1000 <= Date.now()) throw new ApiError("response");
    const session: BackendSession = { token: value.access_token, user, expiresAt: exp * 1000 };
    sessionStorage.setItem(sessionKey, JSON.stringify(session));
  } catch {
    throw new ApiError("response");
  }
}

export function readSession(): BackendSession | null {
  try {
    const stored = JSON.parse(sessionStorage.getItem(sessionKey) ?? "null") as BackendSession | null;
    if (stored && typeof stored.token === "string" && Number.isSafeInteger(stored.expiresAt) &&
      stored.expiresAt > Date.now() && activeUser(stored.user)) return stored;
    clearSession();
  } catch { return null; }
  return null;
}

export function clearSession() {
  sessionStorage.removeItem(sessionKey);
}

/** Confirma el perfil y el rol vigentes antes de abrir el espacio de trabajo. */
export async function fetchProfile(session: BackendSession, signal: AbortSignal): Promise<BackendProfile> {
  const response = await apiRequest("/api/v1/users/me", {
    headers: { Authorization: `Bearer ${session.token}` },
    signal: AbortSignal.any([signal, AbortSignal.timeout(12_000)]),
  });
  const profile = await response.json();
  if (!activeUser(profile) || profile.id !== session.user.id || !("full_name" in profile) || typeof profile.full_name !== "string") {
    throw new ApiError("response");
  }
  return { ...profile, full_name: profile.full_name };
}

export async function signOut(session: BackendSession) {
  clearSession();
  try {
    await apiRequest(`${authPath}/logout`, {
      method: "POST",
      headers: { Authorization: `Bearer ${session.token}` },
    });
  } catch (error) {
    if (!(error instanceof ApiError && error.status === 401)) throw error;
  }
}

export const registerAccount = (email: string, password: string, fullName: string) => post("register", { email, password, full_name: fullName });
export const requestRecovery = (email: string) => post("forgot-password", { email });
export const resetAccountPassword = (token: string, password: string) => post("reset-password", { token, new_password: password });
