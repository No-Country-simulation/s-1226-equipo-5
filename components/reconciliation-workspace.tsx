"use client";

import { useState, useSyncExternalStore, type FormEvent } from "react";
import { ArrowLeft, FileUp, Play } from "lucide-react";
import { demoOperations, demoPayments, parseRecords, reconcile, reconciliationKey, statuses, type Batch, type RecordEntry, type Status } from "./reconciliation";
import "./reconciliation.css";

type Source = { name: string; records: RecordEntry[] };
const changed = "nexo:reconciliation";
const empty = "[]";
const dateTime = new Intl.DateTimeFormat("es-MX", { dateStyle: "short", timeStyle: "short" });

function subscribe(callback: () => void) {
  window.addEventListener(changed, callback);
  window.addEventListener("storage", callback);
  return () => {
    window.removeEventListener(changed, callback);
    window.removeEventListener("storage", callback);
  };
}

export function ReconciliationWorkspace({ organizationId, currency, reviewer }: { organizationId: string; currency: string; reviewer: string }) {
  const key = reconciliationKey(organizationId);
  const batches = JSON.parse(useSyncExternalStore(subscribe, () => localStorage.getItem(key) ?? empty, () => empty)) as Batch[];
  const [view, setView] = useState<"Carga" | "Resultados" | "Historial">("Carga");
  const [payments, setPayments] = useState<Source | null>(null);
  const [operations, setOperations] = useState<Source | null>(null);
  const [batchId, setBatchId] = useState("");
  const [selected, setSelected] = useState("");
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("");
  const [notice, setNotice] = useState("");
  const batch = batches.find(({ id }) => id === batchId) ?? batches[0];
  const result = batch?.results.find((item) => item.key === selected);
  const money = new Intl.NumberFormat("es-MX", { style: "currency", currency });
  const visible = batch?.results.filter((item) => (!filter || item.status === filter) &&
    [item.payment?.id, item.operation?.id, item.payment?.reference, item.operation?.reference]
      .some((value) => value?.toLowerCase().includes(search.trim().toLowerCase()))) ?? [];

  function persist(next: Batch[]) {
    localStorage.setItem(key, JSON.stringify(next));
    window.dispatchEvent(new Event(changed));
  }

  async function importFile(file: File | undefined, setSource: (source: Source | null) => void) {
    setNotice("");
    setSource(null);
    if (!file) return;
    try {
      if (file.size > 2_000_000) throw new Error("El archivo excede el límite de 2 MB.");
      setSource({ name: file.name, records: parseRecords(await file.text()) });
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "No se pudo leer el archivo.");
    }
  }

  function run() {
    if (!payments || !operations) return;
    const entry = {
      id: crypto.randomUUID(), date: new Date().toISOString(),
      payments: payments.name, operations: operations.name,
      operationRecords: operations.records,
      results: reconcile(payments.records, operations.records),
    };
    try {
      persist([entry, ...batches]);
      setBatchId(entry.id);
      setFilter("");
      setSearch("");
      setSelected("");
      setNotice("");
      setView("Resultados");
    } catch {
      setNotice("No se pudo guardar el lote. El almacenamiento del navegador puede estar lleno.");
    }
  }

  function review(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!batch || !result) return;
    const data = new FormData(event.currentTarget);
    const status = data.get("status") as Status;
    const note = String(data.get("note") ?? "").trim();
    if (!statuses.includes(status) || !note) return;
    const operationLine = Number(data.get("operation"));
    const operation = data.has("operation") ? batch.operationRecords?.find((item) => item.line === operationLine) : result.operation;
    if (status === "Conciliada" && (!result.payment?.id || !operation?.id || !operation.date || !operation.cents ||
      batch.results.some((item) => item.key !== result.key && item.status === "Conciliada" &&
        (item.operation?.id === operation.id || item.payment?.id === result.payment?.id)))) {
      setNotice("Para conciliar se requieren un pago y una operación que no estén conciliados en otro caso.");
      return;
    }
    const association = operation?.line === result.operation?.line ? "" : ` · Operación: ${result.operation?.id || "sin asociar"} → ${operation?.id || "sin asociar"}`;
    const entry = { ...result, operation, status, history: [...result.history, { date: new Date().toISOString(), status, note: `${reviewer}: ${note}${association}` }] };
    try {
      persist(batches.map((item) => item.id === batch.id ? { ...item, results: item.results.map((row) => row.key === result.key ? entry : row) } : item));
      event.currentTarget.reset();
      setNotice("Revisión guardada en el historial del caso.");
    } catch {
      setNotice("No se pudo guardar la revisión.");
    }
  }

  function openBatch(id: string) {
    setBatchId(id);
    setSelected("");
    setFilter("");
    setSearch("");
    setNotice("");
    setView("Resultados");
  }

  return <div className="page reconciliation-workspace">
    <section className="welcome"><div><h1>Procesar conciliación</h1><p>Carga archivos, compara los registros y da seguimiento a cada excepción.</p></div></section>
    <div className="recon-tabs" aria-label="Vistas de conciliación">
      {(["Carga", "Resultados", "Historial"] as const).map((item) => <button key={item} aria-pressed={view === item} onClick={() => { setView(item); setNotice(""); setSelected(""); }}>{item}</button>)}
    </div>
    {view === "Carga" && <section className="card management-card">
      <h2>Cargar pagos y operaciones</h2>
      <p>Formato CSV separado por comas. Usa las columnas <code>id,referencia,fecha,importe</code>, fechas AAAA-MM-DD e importes con punto decimal. Moneda del espacio: {currency}.</p>
      <div className="recon-grid">
        <SourceInput label="Pagos recibidos" source={payments} onChange={(file) => void importFile(file, setPayments)} />
        <SourceInput label="Operaciones registradas" source={operations} onChange={(file) => void importFile(file, setOperations)} />
      </div>
      <div className="member-actions">
        <button className="secondary-btn" onClick={() => {
          setPayments({ name: "Pagos de ejemplo", records: parseRecords(demoPayments) });
          setOperations({ name: "Operaciones de ejemplo", records: parseRecords(demoOperations) });
          setNotice("");
        }}>Usar datos de prueba</button>
        <button className="primary" disabled={!payments || !operations} onClick={run}><Play />Ejecutar conciliación</button>
      </div>
    </section>}
    {view === "Historial" && <section className="card management-card">
      <h2>Historial de cargas</h2>
      {!batches.length && <p>Todavía no has procesado archivos en esta organización.</p>}
      <ul className="team-list">{batches.map((item) => <li key={item.id}>
        <div><strong>{item.payments} · {item.operations}</strong><p>{dateTime.format(new Date(item.date))} · {item.results.length} casos</p></div>
        <button className="text-btn" onClick={() => openBatch(item.id)}>Ver resultados</button>
      </li>)}</ul>
    </section>}
    {view === "Resultados" && (!batch ? <section className="card management-card"><h2>Sin resultados</h2><p>Procesa una carga para consultar las coincidencias y diferencias.</p></section> :
      result ? <section className="card management-card">
        <button className="text-btn" onClick={() => { setSelected(""); setNotice(""); }}><ArrowLeft />Volver a resultados</button>
        <h2>Detalle del caso</h2><p><strong>{result.status}</strong> · {result.reason}</p>
        <div className="recon-grid">
          {([["Pago recibido", result.payment], ["Operación registrada", result.operation]] as const).map(([label, record]) => <section className="recon-box" key={label}>
            <h3>{label}</h3>
            {record ? <dl className="settings-details">
              <div><dt>ID</dt><dd>{record.id || "Sin ID"}</dd></div>
              <div><dt>Referencia</dt><dd>{record.reference || "Sin referencia"}</dd></div>
              <div><dt>Fecha</dt><dd>{record.date || "Inválida o vacía"}</dd></div>
              <div><dt>Importe</dt><dd>{record.cents === null ? "Inválido o vacío" : money.format(record.cents / 100)}</dd></div>
            </dl> : <p>No hay un registro asociado.</p>}
          </section>)}
        </div>
        <div className="recon-grid">
          <section><h3>Historial del caso</h3><ol className="recon-history">{result.history.map((item, index) => <li key={index}><strong>{item.status}</strong><small>{dateTime.format(new Date(item.date))}</small><p>{item.note}</p></li>)}</ol></section>
          <form className="management-form recon-review" onSubmit={review}>
            <h3>Registrar revisión manual</h3>
            {result.payment && batch.operationRecords && <label>Operación asociada
              <select name="operation" defaultValue={result.operation?.line ?? ""} key={result.operation?.line ?? "none"}>
                <option value="">Sin asociar</option>
                {batch.operationRecords.filter((item) => item.id).map((item) => <option value={item.line} key={item.line}>{item.id} · {item.reference} · fila {item.line}</option>)}
              </select>
            </label>}
            <label>Resultado<select name="status" defaultValue={result.status} key={result.status}>{statuses.map((status) => <option key={status}>{status}</option>)}</select></label>
            <label>Motivo<textarea name="note" required maxLength={500} rows={3} /></label>
            <button className="primary">Guardar revisión</button>
          </form>
        </div>
      </section> : <section className="card management-card">
        <h2>Resultados de conciliación</h2>
        <p>{batch.payments} · {batch.operations} · {batch.results.length} casos</p>
        <div className="recon-stats">{statuses.map((status) => <button key={status} aria-pressed={filter === status} onClick={() => setFilter(filter === status ? "" : status)}><strong>{batch.results.filter((item) => item.status === status).length}</strong>{status}</button>)}</div>
        <div className="recon-filters">
          <input aria-label="Buscar por ID o referencia" placeholder="Buscar por ID o referencia" value={search} onChange={(event) => setSearch(event.target.value)} />
          <select aria-label="Filtrar por estado" value={filter} onChange={(event) => setFilter(event.target.value)}><option value="">Todos los estados</option>{statuses.map((status) => <option key={status}>{status}</option>)}</select>
        </div>
        <div className="table-wrap"><table><thead><tr><th>Pago</th><th>Operación</th><th>Estado</th><th>Motivo del motor</th><th>Detalle</th></tr></thead>
          <tbody>{visible.map((item) => <tr key={item.key}><td>{item.payment?.id || "—"}</td><td>{item.operation?.id || "—"}</td><td>{item.status}</td><td>{item.reason}</td><td><button className="text-btn" onClick={() => { setSelected(item.key); setNotice(""); }}>Abrir caso</button></td></tr>)}</tbody>
        </table></div>
        {!visible.length && <p>No hay casos para esos filtros.</p>}
      </section>)}
    {notice && <p className="save-message" role="status">{notice}</p>}
  </div>;
}

function SourceInput({ label, source, onChange }: { label: string; source: Source | null; onChange: (file?: File) => void }) {
  const incomplete = source?.records.filter((item) => !item.id || !item.reference || !item.date || item.cents === null || item.cents <= 0).length ?? 0;
  return <label className="recon-box recon-file"><FileUp aria-hidden="true" /><strong>{label}</strong>
    <input type="file" accept=".csv,text/csv" onChange={(event) => { onChange(event.target.files?.[0]); event.target.value = ""; }} />
    {source && <small>{source.name} · {source.records.length} registros · {incomplete} con campos inválidos</small>}
  </label>;
}
