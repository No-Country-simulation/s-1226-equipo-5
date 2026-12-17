export type Identity = { email: string; name: string; role: "admin" | "usuario" };
export type ManagedUser = Identity & { active: boolean; locked?: boolean };
type DemoAccount = ManagedUser & { passwordHash?: string };

const accountsKey = "ai-financial:demo-accounts";
const sessionKey = "ai-financial:demo-session";
const resetKey = "ai-financial:demo-reset";
const changed = "ai-financial:demo-auth";
const demoAccounts: DemoAccount[] = [
  { email: "admin@nexo.demo", name: "Ana Martínez", role: "admin", active: true, locked: true },
  { email: "usuario@nexo.demo", name: "Analista demo", role: "usuario", active: true },
];

export function subscribeAuth(callback: () => void) {
  window.addEventListener(changed, callback);
  window.addEventListener("storage", callback);
  return () => {
    window.removeEventListener(changed, callback);
    window.removeEventListener("storage", callback);
  };
}

function readAccounts(): DemoAccount[] {
  return JSON.parse(localStorage.getItem(accountsKey) ?? JSON.stringify(demoAccounts));
}

const sessionEmail = () => sessionStorage.getItem(sessionKey) ?? localStorage.getItem(sessionKey);
const notify = () => window.dispatchEvent(new Event(changed));
function snapshotFor(accounts: DemoAccount[], preview: boolean, email?: string | null) {
  const session = preview ? demoAccounts[0] : accounts.find((item) => item.active && item.email === email);
  if (!session) return "null";
  return JSON.stringify({
    identity: { email: session.email, name: session.name, role: session.role },
    users: session.role === "admin" ? accounts.map(({ email, name, role, active, locked }) => ({ email, name, role, active, locked: locked || email === session.email })) : [],
  });
}

export const initialAuthSnapshot = (preview: boolean) => snapshotFor(demoAccounts, preview);
export const authSnapshot = (preview = false) => snapshotFor(readAccounts(), preview, preview ? null : sessionEmail());

const emailFrom = (form: FormData) => String(form.get("email") ?? "").trim().toLowerCase();
const nameFrom = (form: FormData) => String(form.get("name") ?? "").trim();
const passwordFrom = (form: FormData) => String(form.get("password") ?? "");
const validPassword = (password: string) => password.length >= 8 && password.length <= 128;
const validEmail = (email: string) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
async function digest(email: string, password: string) {
  const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`${email}\0${password}`));
  return Array.from(new Uint8Array(bytes), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

export async function login(form: FormData) {
  const email = emailFrom(form);
  const password = passwordFrom(form);
  const account = readAccounts().find((item) => item.email === email && item.active);
  if (!account || !validPassword(password)) return false;
  const fallback = email === demoAccounts[0].email ? "AdminDemo2026!" : email === demoAccounts[1].email ? "UsuarioDemo2026!" : null;
  const matches = account.passwordHash ? account.passwordHash === await digest(email, password) : fallback === password;
  if (!matches) return false;
  sessionStorage.removeItem(sessionKey);
  localStorage.removeItem(sessionKey);
  (form.get("remember") === "on" ? localStorage : sessionStorage).setItem(sessionKey, email);
  notify();
  return true;
}

export function logout() {
  sessionStorage.removeItem(sessionKey);
  localStorage.removeItem(sessionKey);
  notify();
}

export async function register(form: FormData) {
  const email = emailFrom(form), name = nameFrom(form), password = passwordFrom(form);
  if (!name || !validEmail(email)) return "Revisa el nombre y el correo.";
  if (!validPassword(password) || password !== form.get("confirmation")) return "Usa entre 8 y 128 caracteres y confirma la misma contraseña.";
  const passwordHash = await digest(email, password);
  const accounts = readAccounts();
  if (accounts.some((item) => item.email === email)) return "Ya existe una cuenta con ese correo.";
  localStorage.setItem(accountsKey, JSON.stringify([...accounts, { email, name, passwordHash, role: "usuario", active: true }]));
  notify();
  return null;
}

export async function saveUser(form: FormData, preview = false) {
  const editing = String(form.get("editing") ?? "");
  const email = editing || emailFrom(form), name = nameFrom(form), password = passwordFrom(form);
  const role = form.get("role");
  if (!name || !validEmail(email) || (role !== "admin" && role !== "usuario")) return "Revisa el nombre, correo y rol.";
  if ((!editing || password) && !validPassword(password)) return "La contraseña debe tener entre 8 y 128 caracteres.";
  const passwordHash = password ? await digest(email, password) : undefined;
  const accounts = readAccounts();
  const admin = preview ? demoAccounts[0] : accounts.find((item) => item.email === sessionEmail());
  if (!admin?.active || admin.role !== "admin") return "No tienes permiso para gestionar usuarios.";
  const existing = accounts.find((item) => item.email === email);
  if (editing && !existing) return "La cuenta no existe.";
  if (!editing && existing) return "Ya existe una cuenta con ese correo.";
  if (existing?.locked || admin.email === email) return "Esta cuenta de administración está protegida.";
  const updated = { email, name, role, active: form.get("active") === "on", passwordHash: passwordHash ?? existing?.passwordHash };
  localStorage.setItem(accountsKey, JSON.stringify([...accounts.filter((item) => item.email !== email), updated]));
  notify();
  return null;
}

export function requestPasswordReset(form: FormData) {
  const email = emailFrom(form);
  if (!validEmail(email)) return { error: "Ingresa un correo válido." };
  if (!readAccounts().some((item) => item.email === email && item.active)) return { error: "La cuenta no existe en esta demostración." };
  const token = crypto.randomUUID();
  sessionStorage.setItem(resetKey, JSON.stringify({ email, token, expires: Date.now() + 30 * 60_000 }));
  return { href: `/demo/restablecer?token=${token}` };
}

export async function resetPassword(token: string, form: FormData) {
  const password = passwordFrom(form);
  if (!validPassword(password) || password !== form.get("confirmation")) return "Usa entre 8 y 128 caracteres y confirma la misma contraseña.";
  const reset = JSON.parse(sessionStorage.getItem(resetKey) ?? "null") as { email: string; token: string; expires: number } | null;
  if (!reset || reset.token !== token || reset.expires <= Date.now()) return "El enlace ha vencido o ya se usó. Solicita uno nuevo.";
  const passwordHash = await digest(reset.email, password);
  if (JSON.parse(sessionStorage.getItem(resetKey) ?? "null")?.token !== token) return "El enlace ya se usó.";
  const accounts = readAccounts();
  if (!accounts.some((item) => item.email === reset.email && item.active)) return "La cuenta no está disponible.";
  localStorage.setItem(accountsKey, JSON.stringify(accounts.map((item) => item.email === reset.email ? { ...item, passwordHash } : item)));
  sessionStorage.removeItem(resetKey);
  notify();
  return null;
}
