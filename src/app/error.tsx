"use client";

import Link from "next/link";
import "@/components/management.css";

export default function RouteError({ reset }: { error: Error; reset: () => void }) {
  return <main className="login-page"><section className="card login-card">
    <h1>No se pudo abrir esta página</h1>
    <p>Inténtalo de nuevo o vuelve al inicio de sesión.</p>
    <div className="login-links"><button className="primary" onClick={reset}>Reintentar</button><Link href="/login">Ir al acceso</Link></div>
  </section></main>;
}
