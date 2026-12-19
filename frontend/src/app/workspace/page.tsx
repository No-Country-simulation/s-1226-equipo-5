"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { WorkspaceDashboard } from "@/components/dashboard";
import { RegionalProvider } from "@/components/regional";
import { clearSession, readSession } from "@/services/auth-service";
import type { BackendSession } from "@/types/auth";

export default function WorkspacePage() {
  const router = useRouter();
  const [session, setSession] = useState<BackendSession | null>(null);

  useEffect(() => {
    let expiry: number | undefined;
    const start = window.setTimeout(() => {
      const current = readSession();
      if (!current) {
        router.replace("/login");
        return;
      }
      setSession(current);
      expiry = window.setTimeout(() => {
        clearSession();
        setSession(null);
        router.replace("/login");
      }, current.expiresAt - Date.now());
    }, 0);
    return () => {
      window.clearTimeout(start);
      window.clearTimeout(expiry);
    };
  }, [router]);

  if (!session) return <main className="login-page"><p role="status">Verificando sesión…</p></main>;
  const { user } = session;
  return <RegionalProvider>
    <WorkspaceDashboard
      identity={{ email: user.email, name: user.email.split("@")[0], role: user.role === "Administrador financiero" ? "admin" : "usuario" }}
      users={[]}
      preview={false}
      accountScope={`api:${user.id}:${user.email}`}
      onExit={() => {
        clearSession();
        setSession(null);
        router.replace("/login");
      }}
    />
  </RegionalProvider>;
}
