"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { FinancialLogo } from "@/components/financial-logo";
import { checkSession } from "@/services/auth-service";
import "@/components/management.css";

export default function WorkspacePage() {
  const [status, setStatus] = useState<"loading" | "active" | "unavailable">("loading");
  useEffect(() => {
    const controller = new AbortController();
    void checkSession(AbortSignal.any([controller.signal, AbortSignal.timeout(12_000)]))
      .then(() => { if (!controller.signal.aborted) setStatus("active"); })
      .catch(() => { if (!controller.signal.aborted) setStatus("unavailable"); });
    return () => controller.abort();
  }, []);
  return <main className="login-page">
    <section className="card login-card">
      <div className="login-heading"><FinancialLogo /><h1>Espacio de trabajo</h1></div>
      <p role="status">{status === "loading" ? "Verificando sesión…" : status === "active" ? "Sesión confirmada." : "No se pudo verificar la sesión."}</p>
      {status === "unavailable" && <div className="login-links"><Link href="/login">Volver a iniciar sesión</Link></div>}
    </section>
  </main>;
}
