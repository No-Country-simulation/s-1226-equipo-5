import type { LoginCredentials } from "@/types/auth";
import { ApiError, apiRequest } from "./api-client";

export function checkSession(signal?: AbortSignal) {
  return apiRequest(process.env.NEXT_PUBLIC_AUTH_SESSION_PATH, { signal });
}

export async function signIn(credentials: LoginCredentials) {
  if (!process.env.NEXT_PUBLIC_AUTH_SESSION_PATH) throw new ApiError("configuration");
  await apiRequest(process.env.NEXT_PUBLIC_AUTH_LOGIN_PATH, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(credentials),
  });
  await checkSession();
}
