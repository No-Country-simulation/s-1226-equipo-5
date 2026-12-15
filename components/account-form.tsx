"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { register, requestPasswordReset, resetPassword } from "@/app/session";
import "./management.css";

type Mode = "register" | "forgot" | "reset";
const headings = {
  register: ["Crear cuenta", "Regístrate para acceder al espacio de conciliación.", "Registrarme"],
  forgot: ["Recuperar contraseña", "Ingresa el correo que usaste para crear tu cuenta.", "Enviar enlace"],
  reset: ["Crear nueva contraseña", "Escribe y confirma tu nueva contraseña.", "Guardar contraseña"],
};

export function AccountForm({ mode, token = "" }: { mode: Mode; token?: string }) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [complete, setComplete] = useState(false);
  const [title, description, submitLabel] = headings[mode];

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setPending(true);
    setError("");
    try {
      const problem = mode === "register" ? await register(data)
        : mode === "forgot" ? (await requestPasswordReset(data)).error
        : await resetPassword(token, data);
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
        <h1>{title}</h1>
        {complete ? <p role="status">{mode === "register" ? "Tu cuenta está lista. Ya puedes iniciar sesión."
          : mode === "forgot" ? "Si el correo está registrado, recibirás un enlace para restablecer tu contraseña."
          : "Tu contraseña se actualizó. Ya puedes iniciar sesión."}</p> : (
          <form onSubmit={submit}>
            <p>{description}</p>
            <div className="login-fields">
              {mode === "register" && <label>Nombre completo<input name="name" autoComplete="name" required maxLength={80} /></label>}
              {mode !== "reset" && <label>Correo electrónico<input name="email" type="email" autoComplete="email" required maxLength={254} /></label>}
              {mode !== "forgot" && <>
                <label>{mode === "reset" ? "Nueva contraseña" : "Contraseña"}<input name="password" type="password" autoComplete="new-password" minLength={8} maxLength={128} required /></label>
                <label>Confirmar contraseña<input name="confirmation" type="password" autoComplete="new-password" minLength={8} maxLength={128} required /></label>
                <small>Usa al menos 8 caracteres.</small>
              </>}
            </div>
            {error && <p className="login-error" role="alert">{error}</p>}
            <button className="primary" disabled={pending}>{pending ? "Procesando…" : submitLabel}</button>
          </form>
        )}
        <div className="login-links">
          <Link href="/">Volver a iniciar sesión</Link>
          {mode === "reset" && !complete && <Link href="/recuperar">Solicitar otro enlace</Link>}
        </div>
      </section>
    </main>
  );
}
