"use server";

import { createHash, createHmac, randomBytes, timingSafeEqual } from "node:crypto";
import { cookies } from "next/headers";
import { hashPassword, readAccounts, updateAccounts, verifyPassword } from "./account-store";

type Role = "admin" | "usuario";

const accounts = [
  { email: "admin@nexo.demo", password: process.env.NEXO_ADMIN_PASSWORD ?? "AdminDemo2026!", role: "admin" },
  { email: "usuario@nexo.demo", password: process.env.NEXO_USER_PASSWORD ?? "UsuarioDemo2026!", role: "usuario" },
] as const;
const cookieName = "nexo-session";
const lifetime = 60 * 60 * 8;

function sign(value: string) {
  return createHmac("sha256", process.env.NEXO_SESSION_SECRET ?? "nexo-demo-only-public-session-secret")
    .update(value)
    .digest("hex");
}

export async function getRole(): Promise<Role | null> {
  const token = (await cookies()).get(cookieName)?.value;
  if (!token) return null;
  const [role, expires, signature] = token.split(".");
  if ((role !== "admin" && role !== "usuario") || !Number.isSafeInteger(Number(expires)) || Number(expires) <= Date.now()) return null;
  if (!signature || !/^[a-f0-9]{64}$/.test(signature)) return null;
  return timingSafeEqual(Buffer.from(signature), Buffer.from(sign(`${role}.${expires}`))) ? role : null;
}

export async function login(form: FormData) {
  const email = String(form.get("email") ?? "").trim().toLowerCase();
  const password = String(form.get("password") ?? "");
  if (password.length > 128) return false;
  const registered = (await readAccounts())[email];
  const demo = accounts.find((item) => item.email === email);
  const valid = registered ? verifyPassword(password, registered.password) : demo?.password === password;
  if (!valid) return false;
  const remember = form.get("remember") === "on";
  const duration = remember ? 30 * 24 * 60 * 60 : lifetime;
  const value = `${demo?.role ?? "usuario"}.${Date.now() + duration * 1000}`;
  (await cookies()).set(cookieName, `${value}.${sign(value)}`, {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    ...(remember ? { maxAge: duration } : {}),
  });
  return true;
}

export async function logout() {
  (await cookies()).delete(cookieName);
}

const emailFrom = (form: FormData) => String(form.get("email") ?? "").trim().toLowerCase();
const validEmail = (email: string) => email.length <= 254 && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
const digest = (token: string) => createHash("sha256").update(token).digest("hex");

function newPassword(form: FormData) {
  const password = String(form.get("password") ?? "");
  return password.length >= 8 && password.length <= 128 && password === form.get("confirmation") ? password : null;
}

export async function register(form: FormData) {
  const email = emailFrom(form);
  const name = String(form.get("name") ?? "").trim();
  const password = newPassword(form);
  if (!name || name.length > 80 || !validEmail(email)) return "Revisa el nombre y el correo.";
  if (!password) return "Usa entre 8 y 128 caracteres y confirma la misma contraseña.";
  return updateAccounts((stored) => {
    if (stored[email] || accounts.some((account) => account.email === email)) {
      return { result: "Ya existe una cuenta con ese correo.", changed: false };
    }
    stored[email] = { name, password: hashPassword(password) };
    return { result: null, changed: true };
  });
}

export async function requestPasswordReset(form: FormData) {
  const email = emailFrom(form);
  if (!validEmail(email)) return { error: "Ingresa un correo válido." };
  const apiKey = process.env.RESEND_API_KEY;
  const sender = process.env.NEXO_RESET_FROM;
  const base = process.env.NEXO_APP_URL;
  if (!apiKey || !sender || !base) return { error: "El envío de correos de recuperación todavía no está configurado." };

  const token = randomBytes(32).toString("hex");
  const hash = digest(token);
  const found = await updateAccounts((stored) => {
    const entry = stored[email];
    const demo = accounts.find((account) => account.email === email);
    if (!entry && !demo) return { result: false, changed: false };
    stored[email] = {
      ...(entry ?? { name: demo!.role, password: hashPassword(demo!.password) }),
      reset: { hash, expires: Date.now() + 30 * 60 * 1000 },
    };
    return { result: true, changed: true };
  });
  if (!found) return { error: null };
  const url = new URL("/restablecer", base);
  url.searchParams.set("token", token);
  const response = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: { Authorization: `Bearer ${apiKey}`, "Content-Type": "application/json" },
    body: JSON.stringify({
      from: sender, to: [email], subject: "Restablece tu contraseña de Nexo",
      text: `Abre este enlace para crear una contraseña nueva. Vence en 30 minutos.\n\n${url}\n\nSi no lo solicitaste, ignora este correo.`,
    }),
  });
  if (!response.ok) throw new Error("No se pudo enviar el correo de recuperación.");
  return { error: null };
}

export async function resetPassword(token: string, form: FormData) {
  const password = newPassword(form);
  if (!password) return "Usa entre 8 y 128 caracteres y confirma la misma contraseña.";
  if (!/^[a-f0-9]{64}$/.test(token)) return "El enlace no es válido. Solicita uno nuevo.";
  const hash = digest(token);
  return updateAccounts((stored) => {
    const entry = Object.values(stored).find((account) => account.reset?.hash === hash);
    if (!entry?.reset || entry.reset.expires <= Date.now()) {
      return { result: "El enlace ha vencido o ya se usó. Solicita uno nuevo.", changed: false };
    }
    entry.password = hashPassword(password);
    delete entry.reset;
    return { result: null, changed: true };
  });
}
