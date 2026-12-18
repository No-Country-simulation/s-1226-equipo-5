"use client";

import { useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { FinancialLogo } from "../financial-logo";
import { ApiError } from "@/services/api-client";
import { signIn } from "@/services/auth-service";
import "../management.css";

export function LoginForm() {
  const router = useRouter();
  const inFlight = useRef(false);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    if (inFlight.current || !form.reportValidity()) return;
    const values = new FormData(form);
    const email = String(values.get("email") ?? "").trim();
    const password = String(values.get("password") ?? "");
    if (!email || !password) return;
    inFlight.current = true;
    setPending(true);
    setMessage("");
    try {
      await signIn({ email, password });
      form.reset();
      router.replace("/workspace");
    } catch (error) {
      if (error instanceof ApiError && error.kind === "configuration") setMessage("El acceso está pendiente de configuración con el backend.");
      else if (error instanceof ApiError && [401, 403].includes(error.status ?? 0)) setMessage("No se pudo iniciar sesión con esas credenciales.");
      else if (error instanceof ApiError && [400, 422].includes(error.status ?? 0)) setMessage("Revisa el correo y la contraseña e inténtalo de nuevo.");
      else setMessage("El servicio de acceso no está disponible. Inténtalo de nuevo en unos minutos.");
    } finally {
      inFlight.current = false;
      setPending(false);
    }
  }

  return <form className="card login-card" method="post" onSubmit={submit} aria-busy={pending}>
    <div className="login-heading"><FinancialLogo /><h1>Iniciar sesión</h1></div>
    <div className="login-fields">
      <label>Correo electrónico<input name="email" type="email" autoComplete="username" required /></label>
      <label>Contraseña<input name="password" type="password" autoComplete="current-password" required /></label>
    </div>
    {message && <p className="login-error" role="alert">{message}</p>}
    <button type="submit" className="primary" disabled={pending}>{pending ? "Ingresando…" : "Ingresar"}</button>
  </form>;
}
