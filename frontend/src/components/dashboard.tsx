"use client";

import { T, RegionalControls, RegionalProvider, useRegional } from "./regional";
import { FinancialLogo, HolidayHat } from "./financial-logo";
import { LoginCarousel, LoginFooter } from "./login-extras";

import { useState, useSyncExternalStore, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ApiError } from "@/services/api-client";
import { signIn } from "@/services/auth-service";
import Image from "next/image";
import "./management.css";
import { authSnapshot, initialAuthSnapshot, subscribeAuth, login, logout, saveUser, type Identity, type ManagedUser } from "./demo-auth";
import { ReconciliationWorkspace, subscribeToReconciliation } from "./reconciliation-workspace";
import { summarize } from "./financial-files";
import { answerClara } from "./clara-answers";
import { reconciliationKey, type Batch } from "./reconciliation";
import {
  ArrowRight, ArrowUpRight, Bell, Building2, Check, Eye, EyeOff, LogOut,
  ChevronDown, ChevronRight, CircleDollarSign, FileText,
  HelpCircle, LayoutDashboard, Menu, MoreHorizontal, Search,
  Settings, ShieldCheck, Sparkles, Store, UploadCloud, Users, WalletCards, X,
} from "lucide-react";

type View = "Resumen" | "Conciliación" | "Movimientos" | "Comercios" | "Reportes" | "Equipo" | "Configuración" | "Conexiones" | "Cargas y resultados";
type Transaction = {
  id: string; merchant: string; initials: string; reference: string; date: string;
  amount: string; method: string; status: "Conciliado" | "Pendiente" | "Revisión"; confidence: number;
};

const transactions: Transaction[] = [
  { id: "#NX-84291", merchant: "Ferretería El Martillo", initials: "FM", reference: "SPEI 773920", date: "Hoy, 10:42", amount: "$24,850.00", method: "SPEI", status: "Conciliado", confidence: 98 },
  { id: "#NX-84290", merchant: "Casa Tornillo", initials: "CT", reference: "DEP 019384", date: "Hoy, 10:16", amount: "$8,420.50", method: "Depósito", status: "Pendiente", confidence: 76 },
  { id: "#NX-84289", merchant: "Materiales San José", initials: "SJ", reference: "SPEI 554120", date: "Hoy, 09:58", amount: "$46,200.00", method: "SPEI", status: "Revisión", confidence: 61 },
  { id: "#NX-84288", merchant: "Todo para Construir", initials: "TC", reference: "TDC 908221", date: "Hoy, 09:21", amount: "$12,680.00", method: "Tarjeta", status: "Conciliado", confidence: 96 },
  { id: "#NX-84287", merchant: "FerroCentro MX", initials: "FC", reference: "SPEI 112087", date: "Hoy, 08:47", amount: "$31,400.00", method: "SPEI", status: "Conciliado", confidence: 99 },
];

const navItems: { label: View; icon: typeof LayoutDashboard }[] = [
  { label: "Resumen", icon: LayoutDashboard }, { label: "Conciliación", icon: WalletCards },
  { label: "Movimientos", icon: CircleDollarSign }, { label: "Comercios", icon: Store },
  { label: "Reportes", icon: FileText },
  { label: "Cargas y resultados", icon: UploadCloud },
];

const managementItems = [
  { label: "Equipo", icon: Users },
  { label: "Configuración", icon: Settings },
] as const;

type Organization = { id: string; name: string; market: string; currency: string };
type Member = { id: string; name: string; email: string; role: string };
const initialWorkspace = {
  activeId: "latam",
  organizations: [{ id: "latam", name: "Operaciones LATAM", market: "México", currency: "MXN" }] as Organization[],
  profile: { name: "Ana Martínez", email: "ana@example.com", language: "Español" },
  members: [
    { id: "diego", name: "Diego Ramírez", email: "diego@example.com", role: "Operaciones" },
    { id: "lucia", name: "Lucía Torres", email: "lucia@example.com", role: "Consulta" },
  ] as Member[],
  notificationsRead: false,
};
const storageKey = "nexo-workspace-v1";
const initialSnapshot = JSON.stringify(initialWorkspace);
const subscribe = (listener: () => void) => {
  window.addEventListener("storage", listener);
  window.addEventListener(storageKey, listener);
  return () => {
    window.removeEventListener("storage", listener);
    window.removeEventListener(storageKey, listener);
  };
};
const initials = (name: string) => name.split(/\s+/).slice(0, 2).map((word) => word[0]).join("").toUpperCase();

export function Dashboard({ preview = false }: { preview?: boolean }) {
  const [entered, setEntered] = useState(false);
  const guest = preview && entered;
  const snapshot = useSyncExternalStore(subscribeAuth, () => authSnapshot(guest), () => initialAuthSnapshot(guest));
  const session = JSON.parse(snapshot) as { identity: Identity; users: ManagedUser[] } | null;
  return <RegionalProvider>
    {session
      ? <WorkspaceDashboard key={session.identity.email} identity={session.identity} users={session.users} preview={guest} onExit={guest ? () => setEntered(false) : logout} />
      : <Login onEnterPreview={preview ? () => setEntered(true) : undefined} />}
  </RegionalProvider>;
}

export function Login({ onEnterPreview, backend = false, logoutUnconfirmed = false }: {
  onEnterPreview?: () => void; backend?: boolean; logoutUnconfirmed?: boolean;
}) {
  const router = useRouter();
  const { t } = useRegional();
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const data = new FormData(event.currentTarget);
    if (onEnterPreview && !String(data.get("email") ?? "").trim() && !data.get("password")) {
      onEnterPreview();
      return;
    }
    setError("");
    setPending(true);
    try {
      if (backend) {
        await signIn({ email: String(data.get("email") ?? "").trim(), password: String(data.get("password") ?? "") });
        router.replace("/workspace");
      } else if (!(await login(data))) setError("Correo o contraseña incorrectos.");
    } catch (problem) {
      if (problem instanceof ApiError && problem.status === 401) setError("Correo o contraseña incorrectos.");
      else if (problem instanceof ApiError && [400, 422].includes(problem.status ?? 0)) setError("Revisa el correo y la contraseña e inténtalo de nuevo.");
      else setError("No pudimos iniciar sesión. Inténtalo de nuevo.");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="login-entry">
      <header className="login-entry-header">
        <FinancialLogo compact />
        <RegionalControls clock />
        <Link href={backend ? "/registro" : "/demo/registro"} className="login-register">{t("Crear cuenta")}</Link>
      </header>
      <main className="login-entry-grid">
      <form className="card login-card" id="login-form" method="post" onSubmit={submit} noValidate={!!onEnterPreview}>
        <div className="login-heading">
          <FinancialLogo />
          <h1><T s="Iniciar sesión" /></h1>
        </div>
        <div className="login-fields">
          <label><T s="Correo electrónico" /><input name="email" type="email" autoComplete="username" placeholder="nombre@empresa.com" required={!onEnterPreview} /></label>
          <div className="password-field">
            <label htmlFor="login-password"><T s="Contraseña" /></label>
            <div className="password-control">
              <input id="login-password" name="password" type={showPassword ? "text" : "password"} autoComplete="current-password" required={!onEnterPreview} />
              <button type="button" aria-label={t(showPassword ? "Ocultar contraseña" : "Mostrar contraseña")} aria-controls="login-password" onClick={() => setShowPassword(!showPassword)}>
                {showPassword ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}
              </button>
            </div>
          </div>
          {!backend && <label className="remember-choice"><input type="checkbox" name="remember" /><T s="Recordarme en este dispositivo" /></label>}
        </div>
        {error && <p className="login-error" role="alert">{t(error)}</p>}
        {logoutUnconfirmed && <p role="status">Cerraste sesión en este navegador. FastAPI no confirmó la revocación del token.</p>}
        <button className="primary" disabled={pending}>{t(pending ? "Ingresando…" : onEnterPreview ? "Iniciar sesión" : "Ingresar")}</button>
        {onEnterPreview && <p className="login-links">Si dejas ambos campos vacíos, entrarás como invitado.</p>}
        <div className="login-links"><Link href={backend ? "/recuperar" : "/demo/recuperar"}><T s="Olvidé mi contraseña" /></Link>
          {backend && <Link href="/demo"><T s="Abrir demo" /></Link>}
        </div>
      </form>
      <LoginCarousel />
      </main>
      <LoginFooter />
    </div>
  );
}

export function WorkspaceDashboard({ identity, users, preview, onExit, accountScope }: {
  identity: Identity; users: ManagedUser[]; preview: boolean; onExit: () => void; accountScope?: string;
}) {
  const { t } = useRegional();
  const isAdmin = identity.role === "admin";
  const [view, setView] = useState<View>("Resumen");
  const [sidebar, setSidebar] = useState(false);
  const [assistant, setAssistant] = useState(false);
  const [workspaceOpen, setWorkspaceOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const workspaceKey = accountScope ? `${storageKey}:${accountScope}` : storageKey;
  const workspace = JSON.parse(useSyncExternalStore(subscribe, () => localStorage.getItem(workspaceKey) ?? initialSnapshot, () => initialSnapshot)) as typeof initialWorkspace;
  function saveWorkspace(changes: Partial<typeof initialWorkspace>) {
    localStorage.setItem(workspaceKey, JSON.stringify({ ...JSON.parse(localStorage.getItem(workspaceKey) ?? initialSnapshot), ...changes }));
    window.dispatchEvent(new Event(storageKey));
  }
  const organization = workspace.organizations.find(({ id }) => id === workspace.activeId) ?? workspace.organizations[0];
  const recordsOrganization = accountScope ? { ...organization, id: `${accountScope}:${organization.id}` } : organization;
  const reconciliationData = useSyncExternalStore(subscribeToReconciliation, () => localStorage.getItem(reconciliationKey(recordsOrganization.id)) ?? "[]", () => "[]");
  const pendingCases = summarize((JSON.parse(reconciliationData) as Batch[])[0]?.results ?? []).pending;
  const displayName = preview ? t("Invitado") : identity.name;
  const firstName = displayName.split(/\s+/)[0];

  const go = (item: View) => { setView(item); setSidebar(false); };

  return (
    <div className="app-shell">
      <aside className={`sidebar ${sidebar ? "open" : ""}`}>
        <div className="brand">
          <div className="brand-mark"><span>{firstName[0].toUpperCase()}</span></div>
          <strong>{firstName}</strong>
        </div>
        <button className="close-mobile" onClick={() => setSidebar(false)} aria-label="Cerrar menú"><X /></button>
        <div className="workspace-control" onKeyDown={(event) => { if (event.key === "Escape") setWorkspaceOpen(false); }}>
          <button className="workspace workspace-trigger" aria-expanded={workspaceOpen} onClick={() => setWorkspaceOpen(!workspaceOpen)}>
            <span className="workspace-icon">{initials(organization.name)}</span>
            <span><strong>{organization.name}</strong><small>{organization.market} · {organization.currency}</small></span>
            <ChevronDown aria-hidden="true" />
          </button>
          {workspaceOpen && <div className="workspace-options">
            {workspace.organizations.map((item) => (
              <button key={item.id} aria-pressed={item.id === organization.id} onClick={() => {
                saveWorkspace({ activeId: item.id });
                setWorkspaceOpen(false);
              }}>
                <span><strong>{item.name}</strong><small>{item.market} · {item.currency}</small></span>
                {item.id === organization.id && <Check aria-label="Activa" />}
              </button>
            ))}
            {isAdmin && <button onClick={() => { go("Configuración"); setWorkspaceOpen(false); }}><Settings /><T s="Administrar organizaciones" /></button>}
          </div>}
        </div>
        <nav>
          <p className="nav-label"><T s="ESPACIO DE TRABAJO" /></p>
          {navItems.map(({ label, icon: Icon }) => <button key={label} className={view === label ? "active" : ""} onClick={() => go(label)}><Icon /><span>{t(label)}</span>{label === "Conciliación" && pendingCases > 0 && <em>{pendingCases}</em>}</button>)}
          <p className="nav-label secondary"><T s="GESTIÓN" /></p>
          {managementItems.filter(({ label }) => isAdmin || label !== "Configuración").map(({ label, icon: Icon }) => (
            <button key={label} className={view === label ? "active" : ""} aria-current={view === label ? "page" : undefined} onClick={() => go(label)}>
              <Icon /><span>{t(label)}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <button className="health connections-link" onClick={() => go("Conexiones")}><span><i /><T s="Fuentes de conciliación" /></span><small><T s="Ver estado de las 3 fuentes de demo" /></small></button>
          <div className="profile"><div className="avatar">{initials(displayName)}</div><div><span>{displayName}</span><small>{preview ? t("Demo") : identity.email}</small><small>{t(isAdmin ? "Administrador financiero" : "Analista de operaciones")}</small></div></div>
          <button type="button" className="logout-button" onClick={onExit}><T s="Cerrar sesión" /></button>
        </div>
      </aside>

      <main>
        <header className="topbar">
          <div><button className="icon-btn menu-btn" onClick={() => setSidebar(true)}><Menu /></button><FinancialLogo compact /><div className="breadcrumbs"><span><T s="Operaciones" /></span><ChevronRight /><b>{t(view)}</b></div></div>
          <div className="top-actions"><button className="search-trigger"><Search /><T s="Buscar" /> <kbd>⌘ K</kbd></button>
            <div className="notification-control" onKeyDown={(event) => { if (event.key === "Escape") setNotificationsOpen(false); }}>
              <button className="icon-btn notify" aria-label={t("Notificaciones")} aria-expanded={notificationsOpen} onClick={() => setNotificationsOpen(!notificationsOpen)}><Bell />{!workspace.notificationsRead && <i />}</button>
              {notificationsOpen && <section className="notification-panel card" aria-label="Notificaciones recientes">
                <div className="card-head"><h2><T s="Notificaciones" /></h2><button className="text-btn" disabled={workspace.notificationsRead} onClick={() => saveWorkspace({ notificationsRead: true })}>{t(workspace.notificationsRead ? "Todo leído" : "Marcar como leídas")}</button></div>
                {pendingCases > 0 && <button onClick={() => { go("Conciliación"); setNotificationsOpen(false); }}>{pendingCases} <T s="requieren revisión" /> <small><T s="Conciliación" /></small></button>}
                <button onClick={() => { go("Conexiones"); setNotificationsOpen(false); }}><T s="Estado de las fuentes de conciliación" /> <small><T s="Conexiones · Demo" /></small></button>
              </section>}
            </div>
            <button className="help"><HelpCircle /><T s="Ayuda" /></button>
            <button type="button" className="dashboard-logout" aria-label={t("Cerrar sesión")} onClick={onExit}><LogOut aria-hidden="true" /><span><T s="Cerrar sesión" /></span></button>
          </div>
        </header>
        <div className="regional-bar"><RegionalControls clock /></div>
        {accountScope && <p className="regional-bar">Sesión conectada a FastAPI · Datos de operaciones locales</p>}

        {view === "Resumen" && <div className="page workspace-overview-heading">
          <section className="welcome"><h1>{t("Resumen")}</h1>
            <button className="primary ask-clara" onClick={() => setAssistant(true)} aria-label={t("Preguntar a Clara")}><ClaraMascot /><T s="Preguntar a Clara" /></button>
          </section>
        </div>}
        {view === "Comercios" ? <Merchants /> :
          view === "Equipo" ? accountScope
            ? <div className="page"><h1>Equipo</h1><p>La integración de la gestión de usuarios está pendiente.</p></div>
            : isAdmin ? <Team users={users} preview={preview} /> : <div className="page"><h1>Equipo</h1><p>Solicita al administrador financiero los cambios de acceso.</p></div> :
          view === "Conexiones" ? <Connections /> :
          view === "Configuración" ? isAdmin && <WorkspaceSettings workspace={workspace} organization={organization} saveWorkspace={saveWorkspace} /> :
          <ReconciliationWorkspace
            key={`${organization.id}:${view}`}
            organizationId={recordsOrganization.id} currency={organization.currency} reviewer={identity.email}
            canDecide={isAdmin}
            authenticated={Boolean(accountScope)}
            initialView={view === "Resumen" ? "Indicadores" : view === "Reportes" ? "Reportes" : view === "Cargas y resultados" ? "Carga" : "Resultados"}
          />}
      </main>

      <button className="ai-fab" aria-label={t("Abrir asistente Clara")} onClick={() => setAssistant(true)}><ClaraMascot /><span><T s="Asistente Clara" /></span></button>
      {assistant && <Assistant firstName={firstName} organization={recordsOrganization} onClose={() => setAssistant(false)} onRecords={() => { go("Cargas y resultados"); setAssistant(false); }} />}
      {sidebar && <div className="backdrop mobile" onClick={() => setSidebar(false)} />}
    </div>
  );
}

const field = (data: FormData, name: string) => String(data.get(name) ?? "").trim();

function Team({ users, preview }: { users: ManagedUser[]; preview: boolean }) {
  const { t } = useRegional();
  const [editing, setEditing] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");
  const user = users.find(({ email }) => email === editing);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setPending(true);
    setMessage("");
    try {
      const problem = await saveUser(data, preview);
      setMessage(problem ?? "Usuario guardado.");
      if (!problem) setEditing(null);
    } catch {
      setMessage("No se pudo guardar el usuario.");
    } finally {
      setPending(false);
    }
  }

  return <div className="page management-page">
    <section className="welcome"><div><h1><T s="Gestión de usuarios" /></h1><p><T s="Registra cuentas, cambia el rol y activa o desactiva el acceso." /></p></div></section>
    <section className="card management-card">
      <div className="card-head"><h2><T s="Usuarios" /></h2><button className="primary" onClick={() => { setEditing(""); setMessage(""); }}><T s="Registrar usuario" /></button></div>
      <ul className="team-list">
        {users.map((item) => <li key={item.email}>
          <div className="avatar">{initials(item.name)}</div>
          <div><strong>{item.name}</strong><p>{item.email}</p></div>
          <span className="role-badge">{t(item.role === "admin" ? "Administrador financiero" : "Analista de operaciones")} · {t(item.active ? "Activo" : "Inactivo")}</span>
          {!item.locked && <div className="member-actions"><button className="secondary-btn" onClick={() => { setEditing(item.email); setMessage(""); }}>Editar</button></div>}
        </li>)}
      </ul>
      {editing !== null && <form className="management-form" key={editing} onSubmit={save}>
        <h3>{t(user ? "Editar usuario" : "Registrar usuario")}</h3>
        <input type="hidden" name="editing" value={editing} />
        <label>Nombre<input name="name" defaultValue={user?.name} required maxLength={80} /></label>
        <label>Correo<input name="email" type="email" defaultValue={user?.email} readOnly={!!user} required /></label>
        <label>Rol<select name="role" defaultValue={user?.role ?? "usuario"}><option value="usuario">{t("Analista de operaciones")}</option><option value="admin">{t("Administrador financiero")}</option></select></label>
        <label>{t(user ? "Nueva contraseña (opcional)" : "Contraseña inicial")}<input name="password" type="password" autoComplete="new-password" minLength={8} maxLength={128} required={!user} /></label>
        <label className="remember-choice"><input name="active" type="checkbox" defaultChecked={user?.active ?? true} /> <T s="Acceso activo" /></label>
        <div className="member-actions"><button type="button" className="secondary-btn" onClick={() => setEditing(null)}>Cancelar</button><button className="primary" disabled={pending}><T s="Guardar usuario" /></button></div>
      </form>}
      <p role="status" className="save-message">{t(message)}</p>
    </section>
  </div>;
}

function WorkspaceSettings({ organization, workspace, saveWorkspace }: {
  organization: Organization; workspace: typeof initialWorkspace; saveWorkspace: (changes: Partial<typeof initialWorkspace>) => void;
}) {
  const { t } = useRegional();
  const [adding, setAdding] = useState(false);
  const [message, setMessage] = useState("");

  function saveOrganization(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const name = field(data, "name");
    const market = field(data, "market");
    if (!name || !market) return;
    const entry = { id: adding ? crypto.randomUUID() : organization.id, name, market, currency: field(data, "currency") };
    const organizations = adding ? [...workspace.organizations, entry] : workspace.organizations.map((item) => item.id === entry.id ? entry : item);
    saveWorkspace({ organizations, activeId: entry.id });
    setAdding(false);
    setMessage("Organización guardada.");
  }

  function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const name = field(data, "name");
    const email = field(data, "email").toLowerCase();
    if (!name || !email) return;
    if (workspace.members.some((item) => item.email.toLowerCase() === email)) {
      setMessage("Ese correo ya está registrado en el equipo.");
      return;
    }
    saveWorkspace({ profile: { name, email, language: workspace.profile.language } });
    setMessage("Perfil guardado.");
  }

  return <div className="page management-page">
    <section className="welcome"><div><h1><T s="Configuración" /></h1><p><T s="Actualiza tu perfil y administra las organizaciones." /></p></div></section>
    <div className="settings-grid">
      <section className="card management-card">
        <div className="card-head"><h2><T s="Organizaciones" /></h2><Building2 aria-hidden="true" /></div>
        <div className="organization-actions">
          <select aria-label="Organización que quieres editar" value={organization.id} onChange={(event) => { setAdding(false); setMessage(""); saveWorkspace({ activeId: event.target.value }); }}>
            {workspace.organizations.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
          <button className="secondary-btn" onClick={() => setAdding(!adding)}>{t(adding ? "Cancelar alta" : "Agregar organización")}</button>
        </div>
        <form className="management-form" key={adding ? "new" : organization.id} onSubmit={saveOrganization}>
          <label><T s="Nombre" /><input name="name" defaultValue={adding ? "" : organization.name} required maxLength={80} /></label>
          <label><T s="Mercado principal" /><input name="market" defaultValue={adding ? "" : organization.market} required maxLength={60} /></label>
          <label><T s="Moneda" /><select name="currency" defaultValue={adding ? "MXN" : organization.currency}>{["MXN", "USD", "COP", "CLP", "PEN", "ARS", "BRL", "VES"].map((item) => <option key={item}>{item}</option>)}</select></label>
          <button className="primary"><T s="Guardar organización" /></button>
        </form>
      </section>
      <section className="card management-card">
        <div className="card-head"><h2><T s="Mi perfil" /></h2><ShieldCheck aria-hidden="true" /></div>
        <form className="management-form" onSubmit={saveProfile}>
          <label><T s="Nombre" /><input name="name" defaultValue={workspace.profile.name} required maxLength={80} /></label>
          <label><T s="Correo" /><input name="email" type="email" defaultValue={workspace.profile.email} required /></label>
          <button className="primary"><T s="Guardar perfil" /></button>
        </form>
      </section>
    </div>
    <p className="save-message" role="status">{t(message)}</p>
  </div>;
}

function Connections() {
  const { t } = useRegional();
  const sources = [
    ["Estado de cuenta bancario", "Aporta transferencias SPEI y depósitos."],
    ["Procesador de tarjetas", "Aporta cobros con tarjeta y liquidaciones."],
    ["Sistema de facturación", "Aporta las facturas que se comparan con los pagos."],
  ];
  return <div className="page management-page">
    <section className="welcome"><div><h1><T s="Fuentes de conciliación" /></h1><p><T s="Consulta de dónde provienen los registros que se comparan al conciliar un pago." /></p></div></section>
    <section className="card management-card">
      <div className="card-head"><div><h2><T s="Estado de las fuentes" /></h2><p><T s="Datos simulados" /></p></div></div>
      <ul className="team-list">{sources.map(([name, description]) => <li key={name}><div><strong>{t(name)}</strong><p>{t(description)}</p></div><span className="role-badge"><T s="Disponible en demo" /></span></li>)}</ul>
    </section>
  </div>;
}

function Merchants(){ return <div className="page"><section className="welcome"><div><p className="eyebrow"><T s="DIRECTORIO B2B" /></p><h1><T s="Comercios" /></h1><p><T s="Consulta la salud operativa de tus clientes ferreteros." /></p></div><button className="primary"><Store /><T s="Nuevo comercio" /></button></section><div className="merchant-grid">{transactions.slice(0,4).map((t,i)=><article className="card merchant-card" key={t.merchant}><div><span className="big-avatar">{t.initials}</span><button><MoreHorizontal /></button></div><h3>{t.merchant}</h3><p><T s="Ciudad de México, MX" /></p><hr/><small><T s="VOLUMEN ESTE MES" /></small><strong>{["$482,650","$318,240","$764,100","$295,680"][i]}</strong><div className="merchant-foot"><span><i/><T s="Cuenta activa" /></span><b>{[98,96,91,97][i]}% <T s="conciliado" /></b></div></article>)}</div></div> }

function ClaraMascot({ large = false }: { large?: boolean }) {
  const size = large ? 64 : 33;
  return (
    <span className={large ? "clara-mascot clara-mascot-large" : "clara-mascot"} aria-hidden="true">
      <Image src="/clara-avatar.webp" alt="" width={size} height={size} unoptimized />
      <HolidayHat />
    </span>
  );
}

function Assistant({ firstName, organization, onClose, onRecords }: {
  firstName: string;
  organization: Organization;
  onClose: () => void;
  onRecords: () => void;
}) {
  const { t, locale, timeZone } = useRegional();
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<{ question: string; answer: ReturnType<typeof answerClara> }[]>([]);
  const suggestions = ["¿Qué pagos se recibieron?", "Ver resultados de conciliación", "¿Qué facturas están pendientes?", "Ver historial de cargas"];

  function ask(value: string, display = value) {
    const prompt = value.trim();
    if (!prompt) return;
    let answer: ReturnType<typeof answerClara>;
    try {
      const batches = JSON.parse(localStorage.getItem(reconciliationKey(organization.id)) ?? "[]") as Batch[];
      answer = answerClara(prompt, batches, organization.currency, locale, timeZone);
    } catch {
      answer = { summary: t("No pude leer las cargas de esta organización. Revisa los registros en Cargas y resultados.") };
    }
    setMessages((current) => [...current, { question: display.trim(), answer }]);
    setQuestion("");
  }

  return <>
    <div className="backdrop" onClick={onClose} />
    <aside className="assistant-panel" aria-label={t("Asistente Clara")}>
      <header><ClaraMascot /><div><b>Clara</b><span>{organization.name}</span></div><button onClick={onClose} aria-label={t("Cerrar chat")}><X /></button></header>
      <div className="chat">
        <div className="ai-welcome"><ClaraMascot large /><h2>{t("Hola")}, {firstName}. {t("¿Qué quieres consultar?")}</h2><p><T s="Busca pagos, conciliaciones, facturas pendientes y revisiones en tus cargas." /></p></div>
        {suggestions.map((value) => <button className="suggestion" key={value} onClick={() => ask(value, t(value))}><Sparkles />{t(value)}<ChevronRight /></button>)}
        <div aria-live="polite">
          {messages.map(({ question, answer }, index) => <div key={index}>
            <p className="clara-question">{question}</p>
            <div className="ai-answer"><p>{answer.summary}</p>
              {answer.details?.length ? <ul>{answer.details.map((item, i) => <li key={i}>{item}</li>)}</ul> : null}
              <button onClick={onRecords}><T s="Abrir cargas y resultados" /> <ArrowRight /></button>
            </div>
          </div>)}
        </div>
      </div>
      <footer>
        <form className="clara-composer" onSubmit={(event) => { event.preventDefault(); ask(question); }}>
          <input aria-label={t("Pregunta para Clara")} value={question} onChange={(event) => setQuestion(event.target.value)} placeholder={t("Pregunta por un pago o referencia…")} maxLength={300} />
          <button aria-label={t("Enviar pregunta")} disabled={!question.trim()}><ArrowUpRight /></button>
        </form>
        <small><T s="Consultas basadas en archivos cargados en esta organización." /></small>
      </footer>
    </aside>
  </>;
}
