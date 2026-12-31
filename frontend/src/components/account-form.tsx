"use client";

import { T, useRegional } from "./regional";
import { FinancialLogo } from "./financial-logo";

import Link from "next/link";
import { useId, useState, type FormEvent } from "react";
import { Eye, EyeOff } from "lucide-react";
import { register, requestPasswordReset, resetPassword } from "./demo-auth";
import { registerAccount, requestRecovery, resetAccountPassword } from "@/services/auth-service";
import { ApiError } from "@/services/api-client";
import "./management.css";

type Mode = "register" | "forgot" | "reset";
const headings = {
  register: ["Crear cuenta", "Regístrate para acceder al espacio de conciliación.", "Registrarme"],
  forgot: ["Recuperar contraseña", "Ingresa el correo que usaste para crear tu cuenta.", "Generar enlace de recuperación"],
  reset: ["Crear nueva contraseña", "Escribe y confirma tu nueva contraseña.", "Guardar contraseña"],
};
const backendPasswordMin = 6;
const backendPasswordMaxBytes = 72;

export function AccountForm({ mode, token = "", backend = false }: { mode: Mode; token?: string; backend?: boolean }) {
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
      const password = String(data.get("password") ?? "");
      if (mode !== "forgot" && password !== data.get("confirmation")) {
        setError("Las contraseñas deben coincidir exactamente, incluidos mayúsculas, acentos y símbolos.");
        return;
      }
      if (backend) {
        const email = String(data.get("email") ?? "").trim();
        if (mode !== "forgot") {
          if ([...password].length < backendPasswordMin) {
            setError("Usa al menos 6 caracteres.");
            return;
          }
          // FastAPI usa bcrypt. El límite en bytes evita que se pierda parte de la contraseña.
          if (new TextEncoder().encode(password).length > backendPasswordMaxBytes) {
            setError("La contraseña supera los 72 bytes. Los acentos y algunos símbolos ocupan más de un byte.");
            return;
          }
        }
        if (mode === "register") await registerAccount(email, password, String(data.get("name") ?? "").trim());
        else if (mode === "forgot") await requestRecovery(email);
        else {
          if (!token) { setError("El enlace no es válido. Solicita uno nuevo."); return; }
          await resetAccountPassword(token, password);
        }
        setComplete(true);
        return;
      }
      if (mode === "forgot") {
        const response = requestPasswordReset(data);
        if (response.error) setError(response.error);
        else if (response.href) { setRecoveryLink(response.href); setComplete(true); }
        return;
      }
      const problem = mode === "register" ? await register(data) : await resetPassword(token, data);
      if (problem) setError(problem);
      else setComplete(true);
    } catch (problem) {
      if (problem instanceof ApiError && problem.status === 409) setError("Ya existe una cuenta con ese correo.");
      else if (problem instanceof ApiError && problem.status === 400 && mode === "reset") setError("El enlace ha vencido o ya se usó. Solicita uno nuevo.");
      else if (problem instanceof ApiError && problem.status === 422) setError("Revisa los datos del formulario.");
      else setError("No pudimos completar la solicitud. Inténtalo de nuevo.");
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="login-page">
      <section className="card login-card">
        <div className="login-heading"><FinancialLogo /><h1>{t(title)}</h1></div>
        {complete ? <p role="status">{t(mode === "register" ? "Tu cuenta está lista. Ya puedes iniciar sesión."
          : mode === "forgot" ? backend ? "Si el correo está registrado, recibirás un enlace para restablecer tu contraseña." : "Tu enlace de demostración está listo."
          : "Tu contraseña se actualizó. Ya puedes iniciar sesión.")}</p> : (
          <form method="post" onSubmit={submit}>
            <p>{t(description)}</p>
            <div className="login-fields">
              {mode === "register" && <label><T s="Nombre completo" /><input name="name" autoComplete="name" required maxLength={80} /></label>}
              {mode !== "reset" && <label><T s="Correo electrónico" /><input name="email" type="email" autoComplete="email" required maxLength={254} /></label>}
              {mode !== "forgot" && <>
                <AccountPasswordField label={mode === "reset" ? "Nueva contraseña" : "Contraseña"} name="password" minLength={backend ? backendPasswordMin : 8} />
                <AccountPasswordField label="Confirmar contraseña" name="confirmation" minLength={backend ? backendPasswordMin : 8} />
                <small id="account-password-guidance">
                  {t(backend ? "Usa al menos 6 caracteres." : "Usa al menos 8 caracteres.")}{" "}
                  {t("Puedes usar mayúsculas, minúsculas, acentos y símbolos. Escríbelos igual en ambos campos.")}
                </small>
              </>}
            </div>
            {error && <p className="login-error" role="alert">{t(error)}</p>}
            <button className="primary" disabled={pending}>{t(pending ? "Procesando…" : backend && mode === "forgot" ? "Enviar enlace" : submitLabel)}</button>
          </form>
        )}
        <div className="login-links">
          {recoveryLink && <Link href={recoveryLink}>Abrir enlace de recuperación</Link>}
          <Link href={backend ? "/login" : "/demo"}><T s="Volver a iniciar sesión" /></Link>
          {mode === "reset" && !complete && <Link href={backend ? "/recuperar" : "/demo/recuperar"}><T s="Solicitar otro enlace" /></Link>}
        </div>
      </section>
    </main>
  );
}

function AccountPasswordField({ label, name, minLength }: {
  label: string;
  name: "password" | "confirmation";
  minLength: number;
}) {
  const id = useId();
  const { t } = useRegional();
  const [visible, setVisible] = useState(false);

  return <div className="password-field">
    <label htmlFor={id}>{t(label)}</label>
    <div className="password-control">
      <input id={id} name={name} type={visible ? "text" : "password"} autoComplete="new-password" autoCapitalize="none" autoCorrect="off" spellCheck={false} aria-describedby="account-password-guidance" minLength={minLength} maxLength={128} required />
      <button type="button" aria-label={t(visible ? "Ocultar contraseña" : "Mostrar contraseña")} aria-controls={id} onClick={() => setVisible(!visible)}>
        {visible ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}
      </button>
    </div>
  </div>;
}
