/** Distingue errores de configuración, red y respuestas de FastAPI. */
export class ApiError extends Error {
  constructor(readonly kind: "configuration" | "network" | "http" | "response", readonly status?: number) {
    super(kind);
    this.name = "ApiError";
  }
}

export async function apiRequest(path: string | undefined, options: RequestInit = {}) {
  const base = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
  if (!base || !path?.startsWith("/") || path.startsWith("//") || /[\\?#]/.test(path)) throw new ApiError("configuration");
  let url: URL;
  try {
    const root = new URL(base === "/" ? window.location.origin : base);
    if (!["http:", "https:"].includes(root.protocol) || root.username || root.password || root.search || root.hash) {
      throw new ApiError("configuration");
    }
    url = new URL(root.pathname.replace(/\/$/, "") + path, root.origin);
    if (url.origin !== root.origin) throw new ApiError("configuration");
  } catch {
    throw new ApiError("configuration");
  }

  let response: Response;
  try {
    response = await fetch(url, {
      ...options,
      credentials: "omit",
      redirect: "error",
      cache: "no-store",
      signal: options.signal ?? AbortSignal.timeout(12_000),
    });
  } catch {
    throw new ApiError("network");
  }
  if (!response.ok) throw new ApiError("http", response.status);
  return response;
}
