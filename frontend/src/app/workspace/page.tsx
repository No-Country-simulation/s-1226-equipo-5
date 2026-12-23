"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { WorkspaceDashboard } from "@/components/dashboard";
import { RegionalProvider } from "@/components/regional";
import { ApiError } from "@/services/api-client";
import { clearSession, fetchProfile, readSession, signOut } from "@/services/auth-service";
import type { BackendProfile, BackendSession } from "@/types/auth";

export default function WorkspacePage() {
  const router = useRouter();
  const [session, setSession] = useState<(BackendSession & { user: BackendProfile }) | null>(null);
  const [status, setStatus] = useState<"checking" | "unavailable" | "closing">("checking");
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    let expiry: number | undefined;
    const controller = new AbortController();
    async function verify() {
      const current = readSession();
      if (!current) {
        router.replace("/login");
        return;
      }
      expiry = window.setTimeout(() => {
        controller.abort();
        clearSession();
        setSession(null);
        router.replace("/login");
      }, current.expiresAt - Date.now());
      try {
        const user = await fetchProfile(current, controller.signal);
        if (!controller.signal.aborted) setSession({ ...current, user });
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof ApiError && (error.status === 401 || error.status === 403)) {
          clearSession();
          router.replace("/login");
        } else {
          setStatus("unavailable");
        }
      }
    }
    void verify();
    return () => {
      controller.abort();
      window.clearTimeout(expiry);
    };
  }, [router, retry]);

  if (!session) return <main className="login-page">
    {status === "unavailable" ? <div className="card login-card">
      <p role="alert">No se pudo verificar la sesión con FastAPI.</p>
      <button className="primary" onClick={() => { setStatus("checking"); setRetry((attempt) => attempt + 1); }}>Reintentar</button>
    </div> : <p role="status">{status === "closing" ? "Cerrando sesión…" : "Verificando sesión…"}</p>}
  </main>;
  const { user } = session;
  return <RegionalProvider>
    <WorkspaceDashboard
      identity={{ email: user.email, name: user.full_name || user.email.split("@")[0], role: user.role === "Administrador financiero" ? "admin" : "usuario" }}
      users={[]}
      preview={false}
      accountScope={`api:${user.id}:${user.email}`}
      onExit={async () => {
        setSession(null);
        setStatus("closing");
        try {
          await signOut(session);
          router.replace("/login");
        } catch {
          router.replace("/login?logout=unconfirmed");
        }
      }}
    />
  </RegionalProvider>;
}
