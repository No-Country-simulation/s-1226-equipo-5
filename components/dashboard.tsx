"use client";

import { useMemo, useState, useSyncExternalStore, type FormEvent } from "react";
import Link from "next/link";
import Image from "next/image";
import "./management.css";
import { login, logout } from "@/app/session";
import { ReconciliationWorkspace } from "./reconciliation-workspace";
import { answerClara } from "./clara-answers";
import { reconciliationKey, type Batch } from "./reconciliation";
import {
  ArrowDownLeft, ArrowRight, ArrowUpRight, Bell, Building2, Check, Eye, EyeOff, LogOut,
  CheckCircle2, ChevronDown, ChevronRight, CircleDollarSign, Clock3, FileText,
  HelpCircle, LayoutDashboard, Menu, MoreHorizontal, PanelLeftClose, Search,
  Settings, ShieldCheck, Sparkles, Store, TriangleAlert, UploadCloud, Users, WalletCards, X,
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
const snapshot = () => localStorage.getItem(storageKey) ?? initialSnapshot;
const initials = (name: string) => name.split(/\s+/).slice(0, 2).map((word) => word[0]).join("").toUpperCase();

function saveWorkspace(changes: Partial<typeof initialWorkspace>) {
  localStorage.setItem(storageKey, JSON.stringify({ ...JSON.parse(snapshot()), ...changes }));
  window.dispatchEvent(new Event(storageKey));
}

type SessionRole = "admin" | "usuario";
export function Dashboard({ role }: { role: SessionRole | null }) {
  return role ? <WorkspaceDashboard key={role} role={role} /> : <Login />;
}

function Login() {
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setError("");
    setPending(true);
    try {
      if (!(await login(data))) setError("Correo o contraseña incorrectos.");
    } catch {
      setError("No pudimos iniciar sesión. Inténtalo de nuevo.");
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="login-page">
      <form className="card login-card" onSubmit={submit}>
        <div className="login-icon"><ShieldCheck aria-hidden="true" /></div>
        <h1>Iniciar sesión</h1>
        <p>Ingresa con tu correo y contraseña para acceder al espacio de conciliación.</p>
        <div className="login-fields">
          <label>Correo electrónico<input name="email" type="email" autoComplete="username" required /></label>
          <div className="password-field">
            <label htmlFor="login-password">Contraseña</label>
            <div className="password-control">
              <input id="login-password" name="password" type={showPassword ? "text" : "password"} autoComplete="current-password" required />
              <button type="button" aria-label={showPassword ? "Ocultar contraseña" : "Mostrar contraseña"} aria-controls="login-password" onClick={() => setShowPassword(!showPassword)}>
                {showPassword ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}
              </button>
            </div>
          </div>
          <label className="remember-choice"><input type="checkbox" name="remember" />Recordarme en este dispositivo</label>
        </div>
        {error && <p className="login-error" role="alert">{error}</p>}
        <button className="primary" disabled={pending}>{pending ? "Ingresando…" : "Ingresar"} <ArrowRight aria-hidden="true" /></button>
        <div className="login-links"><Link href="/registro">Crear cuenta</Link><Link href="/recuperar">Olvidé mi contraseña</Link></div>
      </form>
    </main>
  );
}

function WorkspaceDashboard({ role }: { role: SessionRole }) {
  const isAdmin = role === "admin";
  const [view, setView] = useState<View>("Resumen");
  const [sidebar, setSidebar] = useState(false);
  const [assistant, setAssistant] = useState(false);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("Todos");
  const [selected, setSelected] = useState<Transaction | null>(null);
  const [workspaceOpen, setWorkspaceOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const workspace = JSON.parse(useSyncExternalStore(subscribe, snapshot, () => initialSnapshot)) as typeof initialWorkspace;
  const organization = workspace.organizations.find(({ id }) => id === workspace.activeId) ?? workspace.organizations[0];
  const displayName = isAdmin ? workspace.profile.name : "Usuario demo";
  const firstName = displayName.split(/\s+/)[0];
  const filtered = useMemo(() => transactions.filter((t) =>
    (filter === "Todos" || t.status === filter) && `${t.merchant} ${t.reference} ${t.id}`.toLowerCase().includes(query.toLowerCase())), [filter, query]);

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
            {isAdmin && <button onClick={() => { go("Configuración"); setWorkspaceOpen(false); }}><Settings />Administrar organizaciones</button>}
          </div>}
        </div>
        <nav>
          <p className="nav-label">ESPACIO DE TRABAJO</p>
          {navItems.map(({ label, icon: Icon }) => <button key={label} className={view === label ? "active" : ""} onClick={() => go(label)}><Icon /><span>{label}</span>{label === "Conciliación" && <em>12</em>}</button>)}
          <p className="nav-label secondary">GESTIÓN</p>
          {managementItems.filter(({ label }) => isAdmin || label !== "Configuración").map(({ label, icon: Icon }) => (
            <button key={label} className={view === label ? "active" : ""} aria-current={view === label ? "page" : undefined} onClick={() => go(label)}>
              <Icon /><span>{label}</span>
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <button className="health connections-link" onClick={() => go("Conexiones")}><span><i />Fuentes de conciliación</span><small>Ver estado de las 3 fuentes de demo</small></button>
          <div className="profile"><div className="avatar">{initials(displayName)}</div><div><span>{displayName}</span><small>{isAdmin ? "Administrador" : "Usuario"}</small></div></div>
          <form action={logout}><button className="logout-button">Cerrar sesión</button></form>
        </div>
      </aside>

      <main>
        <header className="topbar">
          <div><button className="icon-btn menu-btn" onClick={() => setSidebar(true)}><Menu /></button><div className="breadcrumbs"><span>Operaciones</span><ChevronRight /><b>{view}</b></div></div>
          <div className="top-actions"><button className="search-trigger"><Search />Buscar <kbd>⌘ K</kbd></button>
            <div className="notification-control" onKeyDown={(event) => { if (event.key === "Escape") setNotificationsOpen(false); }}>
              <button className="icon-btn notify" aria-label="Notificaciones" aria-expanded={notificationsOpen} onClick={() => setNotificationsOpen(!notificationsOpen)}><Bell />{!workspace.notificationsRead && <i />}</button>
              {notificationsOpen && <section className="notification-panel card" aria-label="Notificaciones recientes">
                <div className="card-head"><h2>Notificaciones</h2><button className="text-btn" disabled={workspace.notificationsRead} onClick={() => saveWorkspace({ notificationsRead: true })}>{workspace.notificationsRead ? "Todo leído" : "Marcar como leídas"}</button></div>
                <button onClick={() => { go("Conciliación"); setNotificationsOpen(false); }}>3 movimientos requieren revisión <small>Conciliación · Demo</small></button>
                <button onClick={() => { go("Conexiones"); setNotificationsOpen(false); }}>Estado de las fuentes de conciliación <small>Conexiones · Demo</small></button>
              </section>}
            </div>
            <button className="help"><HelpCircle />Ayuda</button>
            <form action={logout}><button className="dashboard-logout" aria-label="Cerrar sesión"><LogOut aria-hidden="true" /><span>Cerrar sesión</span></button></form>
          </div>
        </header>

        {view === "Resumen" ? <Overview firstName={firstName} onOpen={() => setView("Conciliación")} onAssistant={() => setAssistant(true)} onSelect={setSelected} /> :
          view === "Conciliación" || view === "Movimientos" ? <Operations view={view} filtered={filtered} query={query} setQuery={setQuery} filter={filter} setFilter={setFilter} onSelect={setSelected} onImport={() => go("Cargas y resultados")} /> :
          view === "Cargas y resultados" ? <ReconciliationWorkspace key={organization.id} organizationId={organization.id} currency={organization.currency} reviewer={displayName} /> :
          view === "Comercios" ? <Merchants /> :
          view === "Reportes" ? <Reports /> :
          view === "Equipo" ? <Team workspace={workspace} canManage={isAdmin} /> :
          view === "Conexiones" ? <Connections /> : isAdmin && <WorkspaceSettings workspace={workspace} organization={organization} />}
      </main>

      <button className="ai-fab" aria-label="Abrir asistente Clara" onClick={() => setAssistant(true)}><ClaraMascot /><span>Asistente Clara</span></button>
      {assistant && <Assistant firstName={firstName} organization={organization} onClose={() => setAssistant(false)} onRecords={() => { go("Cargas y resultados"); setAssistant(false); }} />}
      {selected && <TransactionDrawer item={selected} onClose={() => setSelected(null)} />}
      {sidebar && <div className="backdrop mobile" onClick={() => setSidebar(false)} />}
    </div>
  );
}

const field = (data: FormData, name: string) => String(data.get(name) ?? "").trim();

function Team({ workspace, canManage }: { workspace: typeof initialWorkspace; canManage: boolean }) {
  const [memberId, setMemberId] = useState<string | null>(null);
  const [removeId, setRemoveId] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const member = workspace.members.find(({ id }) => id === memberId);

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canManage) return;
    const data = new FormData(event.currentTarget);
    const name = field(data, "name");
    const email = field(data, "email").toLowerCase();
    if (!name || !email) return;
    if ([workspace.profile, ...workspace.members.filter(({ id }) => id !== memberId)].some((item) => item.email.toLowerCase() === email)) {
      setMessage("Ya existe una persona con ese correo.");
      return;
    }
    const entry = { id: member?.id ?? crypto.randomUUID(), name, email, role: field(data, "role") };
    saveWorkspace({ members: member ? workspace.members.map((item) => item.id === member.id ? entry : item) : [...workspace.members, entry] });
    setMemberId(null);
    setMessage("Cambios guardados.");
  }

  return <div className="page management-page">
    <section className="welcome"><div><h1>Equipo</h1><p>{canManage ? "Contacta a tus compañeros y administra sus roles." : "Consulta los integrantes del equipo y contáctalos por correo."}</p></div></section>
    <section className="card management-card">
      <div className="card-head"><h2>Miembros</h2>{canManage && <button className="primary" onClick={() => { setMemberId(""); setMessage(""); }}>Agregar persona</button>}</div>
      <ul className="team-list">
        <li><div className="avatar">{initials(workspace.profile.name)}</div><div><strong>{workspace.profile.name}{canManage ? " (tú)" : ""}</strong><p>{workspace.profile.email}</p></div><span className="role-badge">Administración</span>{!canManage && <div className="member-actions"><a className="secondary-btn" href={`mailto:${encodeURIComponent(workspace.profile.email)}`}>Contactar</a></div>}</li>
        {workspace.members.map((item) => <li key={item.id}>
          <div className="avatar">{initials(item.name)}</div><div><strong>{item.name}</strong><p>{item.email}</p></div><span className="role-badge">{item.role}</span>
          <div className="member-actions">
            <a className="secondary-btn" href={`mailto:${encodeURIComponent(item.email)}`}>Contactar</a>
            {canManage && <><button className="secondary-btn" onClick={() => { setMemberId(item.id); setMessage(""); }}>Editar</button>
            <button className="secondary-btn" onClick={() => setRemoveId(item.id)}>Quitar</button></>}
          </div>
          {removeId === item.id && <div className="member-actions"><p>¿Quitar a {item.name}?</p>
            <button className="secondary-btn" onClick={() => setRemoveId(null)}>Cancelar</button>
            <button className="primary" onClick={() => {
              saveWorkspace({ members: workspace.members.filter(({ id }) => id !== item.id) });
              if (memberId === item.id) setMemberId(null);
              setRemoveId(null);
              setMessage("Persona retirada del equipo.");
            }}>Confirmar</button>
          </div>}
        </li>)}
      </ul>
      {memberId !== null && <form className="management-form" key={memberId} onSubmit={save}>
        <h3>{member ? "Editar persona" : "Agregar persona"}</h3>
        <label>Nombre<input name="name" defaultValue={member?.name} required maxLength={80} /></label>
        <label>Correo<input name="email" type="email" defaultValue={member?.email} required /></label>
        <label>Rol<select name="role" defaultValue={member?.role ?? "Operaciones"}><option>Administración</option><option>Operaciones</option><option>Consulta</option></select></label>
        <p>Administración gestiona accesos. Operaciones revisa conciliaciones. Consulta accede a movimientos y reportes.</p>
        <div className="member-actions"><button type="button" className="secondary-btn" onClick={() => setMemberId(null)}>Cancelar</button><button className="primary">Guardar persona</button></div>
      </form>}
      <p className="save-message" role="status">{message}</p>
    </section>
  </div>;
}

function WorkspaceSettings({ organization, workspace }: { organization: Organization; workspace: typeof initialWorkspace }) {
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
    saveWorkspace({ profile: { name, email, language: field(data, "language") } });
    setMessage("Perfil guardado.");
  }

  return <div className="page management-page">
    <section className="welcome"><div><h1>Configuración</h1><p>Actualiza tu perfil y administra las organizaciones.</p></div></section>
    <div className="settings-grid">
      <section className="card management-card">
        <div className="card-head"><h2>Organizaciones</h2><Building2 aria-hidden="true" /></div>
        <div className="organization-actions">
          <select aria-label="Organización que quieres editar" value={organization.id} onChange={(event) => { setAdding(false); setMessage(""); saveWorkspace({ activeId: event.target.value }); }}>
            {workspace.organizations.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
          <button className="secondary-btn" onClick={() => setAdding(!adding)}>{adding ? "Cancelar alta" : "Agregar organización"}</button>
        </div>
        <form className="management-form" key={adding ? "new" : organization.id} onSubmit={saveOrganization}>
          <label>Nombre<input name="name" defaultValue={adding ? "" : organization.name} required maxLength={80} /></label>
          <label>Mercado principal<input name="market" defaultValue={adding ? "" : organization.market} required maxLength={60} /></label>
          <label>Moneda<select name="currency" defaultValue={adding ? "MXN" : organization.currency}>{["MXN", "USD", "COP", "CLP", "PEN", "ARS", "BRL", "VES"].map((item) => <option key={item}>{item}</option>)}</select></label>
          <button className="primary">Guardar organización</button>
        </form>
      </section>
      <section className="card management-card">
        <div className="card-head"><h2>Mi perfil</h2><ShieldCheck aria-hidden="true" /></div>
        <form className="management-form" onSubmit={saveProfile}>
          <label>Nombre<input name="name" defaultValue={workspace.profile.name} required maxLength={80} /></label>
          <label>Correo<input name="email" type="email" defaultValue={workspace.profile.email} required /></label>
          <label>Idioma preferido<select name="language" defaultValue={workspace.profile.language}><option>Español</option><option>Inglés</option><option>Portugués</option></select></label>
          <button className="primary">Guardar perfil</button>
        </form>
      </section>
    </div>
    <p className="save-message" role="status">{message}</p>
  </div>;
}

function Connections() {
  const sources = [
    ["Estado de cuenta bancario", "Aporta transferencias SPEI y depósitos."],
    ["Procesador de tarjetas", "Aporta cobros con tarjeta y liquidaciones."],
    ["Sistema de facturación", "Aporta las facturas que se comparan con los pagos."],
  ];
  return <div className="page management-page">
    <section className="welcome"><div><h1>Fuentes de conciliación</h1><p>Consulta de dónde provienen los registros que se comparan al conciliar un pago.</p></div></section>
    <section className="card management-card">
      <div className="card-head"><div><h2>Estado de las fuentes</h2><p>Datos simulados</p></div></div>
      <ul className="team-list">{sources.map(([name, description]) => <li key={name}><div><strong>{name}</strong><p>{description}</p></div><span className="role-badge">Disponible en demo</span></li>)}</ul>
    </section>
  </div>;
}

function Overview({ firstName, onOpen, onAssistant, onSelect }: { firstName: string; onOpen: () => void; onAssistant: () => void; onSelect: (t: Transaction) => void }) {
  return <div className="page">
    <section className="welcome"><div><p className="eyebrow">SÁBADO, 12 DE DICIEMBRE</p><h1>Buenos días, {firstName} <span>👋</span></h1><p>Aquí tienes el pulso de tus operaciones de hoy.</p></div><button className="primary ask-clara" onClick={onAssistant} aria-label="Preguntar a Clara"><ClaraMascot />Preguntar a Clara</button></section>
    <section className="metrics">
      <Metric icon={CircleDollarSign} tone="mint" label="Volumen procesado" value="$1,284,620" foot="12.4% vs. ayer" up />
      <Metric icon={CheckCircle2} tone="blue" label="Conciliado automáticamente" value="94.8%" foot="1,248 transacciones" />
      <Metric icon={Clock3} tone="amber" label="Pendiente por conciliar" value="12" foot="$84,320 por revisar" warning />
      <Metric icon={TriangleAlert} tone="coral" label="Requiere atención" value="3" foot="2 con prioridad alta" warning />
    </section>
    <section className="dashboard-grid">
      <div className="card chart-card"><div className="card-head"><div><h2>Flujo de conciliación</h2><p>Últimos 7 días</p></div><button className="select-btn">Esta semana <ChevronDown /></button></div><div className="chart-summary"><strong>$6.82M</strong><span><ArrowUpRight /> 8.2%</span><small>volumen total</small></div><div className="bar-chart">{[56,70,61,85,77,92,68].map((h,i)=><div className="bar-col" key={i}><div className="bar-bg"><i style={{height:`${h}%`}} /><b style={{height:`${Math.max(8, 100-h)}%`}} /></div><span>{["Lun","Mar","Mié","Jue","Vie","Sáb","Dom"][i]}</span></div>)}</div><div className="legend"><span><i className="green" />Conciliado</span><span><i className="purple" />Por revisar</span></div></div>
      <div className="card pending-card"><div className="card-head"><div><h2>Atención requerida</h2><p>Excepciones más urgentes</p></div><button className="text-btn" onClick={onOpen}>Ver todas <ArrowRight /></button></div>
        {[{icon:"$",title:"Monto no coincide",sub:"Materiales San José",amount:"$46,200",tone:"coral"},{icon:"?",title:"Pago sin referencia",sub:"Casa Tornillo",amount:"$8,420",tone:"amber"},{icon:"!",title:"Posible duplicado",sub:"Ferretera del Norte",amount:"$29,700",tone:"purple"}].map(x=><button className="exception" key={x.title} onClick={onOpen}><span className={`exception-icon ${x.tone}`}>{x.icon}</span><span><b>{x.title}</b><small>{x.sub}</small></span><strong>{x.amount}</strong><ChevronRight /></button>)}
        <div className="ai-tip"><Sparkles /><div><b>Clara encontró 2 coincidencias</b><span>Puedes resolverlas con un solo clic.</span></div><button onClick={onOpen}>Revisar</button></div>
      </div>
    </section>
    <section className="card activity"><div className="card-head"><div><h2>Actividad reciente</h2><p>Movimientos procesados en tiempo real</p></div><button className="text-btn" onClick={onOpen}>Ver movimientos <ArrowRight /></button></div><TransactionTable rows={transactions.slice(0,4)} onSelect={onSelect} /></section>
  </div>;
}

function Metric({ icon: Icon, tone, label, value, foot, up, warning }: { icon: typeof CircleDollarSign; tone:string; label:string; value:string; foot:string; up?:boolean; warning?:boolean }) {
  return <article className="metric-card"><div className={`metric-icon ${tone}`}><Icon /></div><div className="metric-copy"><span>{label}</span><strong>{value}</strong><small className={up ? "positive" : warning ? "warn" : ""}>{up && <ArrowUpRight />}{warning && <span className="dot" />}{foot}</small></div><button><MoreHorizontal /></button></article>;
}

function Operations({ view, filtered, query, setQuery, filter, setFilter, onSelect, onImport }: { view: View; filtered: Transaction[]; query:string; setQuery:(x:string)=>void; filter:string; setFilter:(x:string)=>void; onSelect:(t:Transaction)=>void; onImport:()=>void }) {
  return <div className="page operations-page"><section className="welcome"><div><p className="eyebrow">CENTRO DE OPERACIONES</p><h1>{view}</h1><p>{view === "Conciliación" ? "Resuelve excepciones y valida coincidencias sugeridas por Clara." : "Consulta y audita todos los movimientos de tu operación."}</p></div><button className="primary" onClick={onImport} aria-label="Importar archivo"><UploadCloud />Importar archivo</button></section>
    <div className="stats-strip"><div><CheckCircle2 /><span><b>1,248</b> conciliados hoy</span></div><div><Clock3 /><span><b>12</b> pendientes</span></div><div><TriangleAlert /><span><b>3</b> requieren revisión</span></div><div className="automation"><Sparkles /><span><b>94.8%</b> automatización</span></div></div>
    <section className="card transactions-card"><div className="table-tools"><div className="tabs">{["Todos","Pendiente","Revisión","Conciliado"].map(x=><button key={x} className={filter===x?"active":""} onClick={()=>setFilter(x)}>{x}{x==="Pendiente"&&<em>12</em>}</button>)}</div><label><Search /><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="Buscar comercio o referencia..." /></label></div><TransactionTable rows={filtered} onSelect={onSelect} detailed /><div className="table-footer"><span>Mostrando {filtered.length} de 1,263 movimientos</span><div><button disabled>Anterior</button><button>Siguiente</button></div></div></section>
  </div>;
}

function TransactionTable({ rows, onSelect, detailed }: { rows: Transaction[]; onSelect:(t:Transaction)=>void; detailed?:boolean }) {
  return <div className="table-wrap"><table><thead><tr><th>COMERCIO</th><th>REFERENCIA</th><th>FECHA</th><th>MÉTODO</th>{detailed&&<th>CONFIANZA IA</th>}<th>MONTO</th><th>ESTADO</th><th /></tr></thead><tbody>{rows.map(t=><tr key={t.id} onClick={()=>onSelect(t)}><td><div className="merchant"><span>{t.initials}</span><div><b>{t.merchant}</b><small>{t.id}</small></div></div></td><td>{t.reference}</td><td>{t.date}</td><td>{t.method}</td>{detailed&&<td><div className="confidence"><i><b style={{width:`${t.confidence}%`}} /></i><span>{t.confidence}%</span></div></td>}<td><strong>{t.amount}</strong><small className="currency">MXN</small></td><td><Status value={t.status} /></td><td><button><MoreHorizontal /></button></td></tr>)}</tbody></table>{rows.length===0&&<div className="empty"><Search /><h3>Sin resultados</h3><p>Prueba con otro comercio, referencia o filtro.</p></div>}</div>;
}

function Status({ value }: { value: Transaction["status"] }) { return <span className={`status ${value.toLowerCase().replace("ó","o")}`}><i />{value}</span>; }

function Merchants(){ return <div className="page"><section className="welcome"><div><p className="eyebrow">DIRECTORIO B2B</p><h1>Comercios</h1><p>Consulta la salud operativa de tus clientes ferreteros.</p></div><button className="primary"><Store />Nuevo comercio</button></section><div className="merchant-grid">{transactions.slice(0,4).map((t,i)=><article className="card merchant-card" key={t.merchant}><div><span className="big-avatar">{t.initials}</span><button><MoreHorizontal /></button></div><h3>{t.merchant}</h3><p>Ciudad de México, MX</p><hr/><small>VOLUMEN ESTE MES</small><strong>{["$482,650","$318,240","$764,100","$295,680"][i]}</strong><div className="merchant-foot"><span><i/>Cuenta activa</span><b>{[98,96,91,97][i]}% conciliado</b></div></article>)}</div></div> }

function Reports(){ return <div className="page"><section className="welcome"><div><p className="eyebrow">ANÁLISIS OPERATIVO</p><h1>Reportes</h1><p>Indicadores para entender y mejorar tu proceso de conciliación.</p></div><button className="primary"><FileText />Exportar reporte</button></section><section className="report-hero card"><div><span className="report-badge"><Sparkles/>ANÁLISIS DE CLARA</span><h2>Tu operación es 18% más eficiente este mes</h2><p>La automatización evitó aproximadamente 42 horas de revisión manual y redujo las excepciones recurrentes.</p><button>Ver análisis completo <ArrowRight/></button></div><div className="donut"><div><strong>94.8%</strong><span>automatizado</span></div></div></section></div> }

function ClaraMascot({ large = false }: { large?: boolean }) {
  const size = large ? 64 : 33;
  return (
    <Image
      className={large ? "clara-mascot clara-mascot-large" : "clara-mascot"}
      src="/clara-avatar.webp"
      alt=""
      width={size}
      height={size}
      unoptimized
    />
  );
}

function Assistant({ firstName, organization, onClose, onRecords }: {
  firstName: string;
  organization: Organization;
  onClose: () => void;
  onRecords: () => void;
}) {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<{ question: string; answer: ReturnType<typeof answerClara> }[]>([]);
  const suggestions = ["¿Qué pagos se recibieron?", "Ver resultados de conciliación", "¿Qué facturas están pendientes?", "Ver historial de cargas"];

  function ask(value: string) {
    const prompt = value.trim();
    if (!prompt) return;
    let answer: ReturnType<typeof answerClara>;
    try {
      const batches = JSON.parse(localStorage.getItem(reconciliationKey(organization.id)) ?? "[]") as Batch[];
      answer = answerClara(prompt, batches, organization.currency);
    } catch {
      answer = { summary: "No pude leer las cargas de esta organización. Revisa los registros en Cargas y resultados." };
    }
    setMessages((current) => [...current, { question: prompt, answer }]);
    setQuestion("");
  }

  return <>
    <div className="backdrop" onClick={onClose} />
    <aside className="assistant-panel" aria-label="Asistente Clara">
      <header><ClaraMascot /><div><b>Clara</b><span>{organization.name}</span></div><button onClick={onClose} aria-label="Cerrar chat"><X /></button></header>
      <div className="chat">
        <div className="ai-welcome"><ClaraMascot large /><h2>Hola, {firstName}. ¿Qué quieres consultar?</h2><p>Busca pagos, conciliaciones, facturas pendientes y revisiones en tus cargas.</p></div>
        {suggestions.map((value) => <button className="suggestion" key={value} onClick={() => ask(value)}><Sparkles />{value}<ChevronRight /></button>)}
        <div aria-live="polite">
          {messages.map(({ question, answer }, index) => <div key={index}>
            <p className="clara-question">{question}</p>
            <div className="ai-answer"><p>{answer.summary}</p>
              {answer.details?.length ? <ul>{answer.details.map((item, i) => <li key={i}>{item}</li>)}</ul> : null}
              <button onClick={onRecords}>Abrir cargas y resultados <ArrowRight /></button>
            </div>
          </div>)}
        </div>
      </div>
      <footer>
        <form className="clara-composer" onSubmit={(event) => { event.preventDefault(); ask(question); }}>
          <input aria-label="Pregunta para Clara" value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Pregunta por un pago o referencia…" maxLength={300} />
          <button aria-label="Enviar pregunta" disabled={!question.trim()}><ArrowUpRight /></button>
        </form>
        <small>Consultas basadas en archivos cargados en esta organización.</small>
      </footer>
    </aside>
  </>;
}

function TransactionDrawer({item,onClose}:{item:Transaction;onClose:()=>void}) { return <><div className="backdrop" onClick={onClose}/><aside className="drawer"><header><div><span>DETALLE DEL MOVIMIENTO</span><h2>{item.id}</h2></div><button onClick={onClose}><X/></button></header><div className="drawer-body"><div className="amount-block"><small>MONTO RECIBIDO</small><strong>{item.amount}</strong><span>MXN</span><Status value={item.status}/></div><div className="match-card"><div><Sparkles/><span><b>Coincidencia sugerida por IA</b><small>{item.confidence}% de confianza</small></span></div><div className="progress"><i style={{width:`${item.confidence}%`}}/></div></div><h3>Información del pago</h3><dl><div><dt>Comercio</dt><dd>{item.merchant}</dd></div><div><dt>Referencia bancaria</dt><dd>{item.reference}</dd></div><div><dt>Fecha y hora</dt><dd>{item.date}</dd></div><div><dt>Método</dt><dd>{item.method}</dd></div></dl><h3>Registro relacionado</h3><div className="invoice"><div><FileText/></div><span><b>Factura F-{item.id.slice(4)}</b><small>Vencimiento: 15 dic 2026</small></span><strong>{item.amount}</strong></div></div><footer><button className="secondary-btn">Marcar para revisión</button><button className="primary" onClick={onClose}><Check/>Confirmar conciliación</button></footer></aside></> }
