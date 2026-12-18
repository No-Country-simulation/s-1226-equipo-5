"use client";

import { T, useRegional } from "./regional";
import { FinancialLogo } from "./financial-logo";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { register, requestPasswordReset, resetPassword } from "./demo-auth";
import "./management.css";

type Mode = "register" | "forgot" | "reset";
const headings = {
  register: ["Crear cuenta", "Regístrate para acceder al espacio de conciliación.", "Registrarme"],
  forgot: ["Recuperar contraseña", "Ingresa el correo que usaste para crear tu cuenta.", "Generar enlace de recuperación"],
  reset: ["Crear nueva contraseña", "Escribe y confirma tu nueva contraseña.", "Guardar contraseña"],
};

export function AccountForm({ mode, token = "" }: { mode: Mode; token?: string }) {
  const { t } = useRegional();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [complete, setComplete] = useState(false);
  const [recoveryLink, setRecoveryLink] = useState("");
  const [title, description, submitLabel] = headings[mode];

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setPending(true);
    setError("");
    try {
      if (mode === "forgot") {
        const response = requestPasswordReset(data);
        if (response.error) setError(response.error);
        else if (response.href) { setRecoveryLink(response.href); setComplete(true); }
        return;
      }
      const problem = mode === "register" ? await register(data) : await resetPassword(token, data);
      if (problem) setError(problem);
      else setComplete(true);
    } catch {
      setError("No pudimos completar la solicitud. Inténtalo de nuevo.");
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="login-page">
      <section className="card login-card">
        <div className="login-heading"><FinancialLogo /><h1>{t(title)}</h1></div>
        {complete ? <p role="status">{t(mode === "register" ? "Tu cuenta está lista. Ya puedes iniciar sesión."
          : mode === "forgot" ? "Tu enlace de demostración está listo."
          : "Tu contraseña se actualizó. Ya puedes iniciar sesión.")}</p> : (
          <form method="post" onSubmit={submit}>
            <p>{t(description)}</p>
            <div className="login-fields">
              {mode === "register" && <label><T s="Nombre completo" /><input name="name" autoComplete="name" required maxLength={80} /></label>}
              {mode !== "reset" && <label><T s="Correo electrónico" /><input name="email" type="email" autoComplete="email" required maxLength={254} /></label>}
              {mode !== "forgot" && <>
                <label>{t(mode === "reset" ? "Nueva contraseña" : "Contraseña")}<input name="password" type="password" autoComplete="new-password" minLength={8} maxLength={128} required /></label>
                <label><T s="Confirmar contraseña" /><input name="confirmation" type="password" autoComplete="new-password" minLength={8} maxLength={128} required /></label>
                <small><T s="Usa al menos 8 caracteres." /></small>
              </>}
            </div>
            {error && <p className="login-error" role="alert">{t(error)}</p>}
            <button className="primary" disabled={pending}>{t(pending ? "Procesando…" : submitLabel)}</button>
          </form>
        )}
        <div className="login-links">
          {recoveryLink && <Link href={recoveryLink}>Abrir enlace de recuperación</Link>}
          <Link href="/demo"><T s="Volver a iniciar sesión" /></Link>
          {mode === "reset" && !complete && <Link href="/demo/recuperar"><T s="Solicitar otro enlace" /></Link>}
        </div>
      </section>
    </main>
  );
}
