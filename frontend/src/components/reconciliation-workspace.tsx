"use client";

import { T, useRegional } from "./regional";

import { useState, useSyncExternalStore, type FormEvent } from "react";
import { ArrowLeft, Play } from "lucide-react";
import { classification, currencies, demoOperations, demoPayments, financialColumns, normalizeRecord, parseRecords, paymentStates, reconcile, reconciliationKey, statuses, type Batch, type Rates, type RecordEntry, type Result, type Status } from "./reconciliation";
import { summarize } from "./financial-files";
import { SourceUpload, UploadIssues, sourceLabels, type UploadEntry } from "./source-upload";
import { ActivitySummary } from "./activity-summary";
import { matchesCase } from "./activity-summary-data";
import { OperationReports } from "./operation-reports";
import "./reconciliation.css";

type Source = { name: string; records: RecordEntry[] };
export const reconciliationChanged = "nexo:reconciliation";
const empty = "[]";

export function subscribeToReconciliation(callback: () => void) {
  window.addEventListener(reconciliationChanged, callback);
  window.addEventListener("storage", callback);
  return () => {
    window.removeEventListener(reconciliationChanged, callback);
    window.removeEventListener("storage", callback);
  };
}

const views = ["Carga", "Resultados", "Historial", "Indicadores", "Reportes"] as const;
type WorkspaceView = typeof views[number];
const decisions: Status[] = ["Pendiente de revisión", "Conciliada", "Rechazada"];

export function ReconciliationWorkspace({ organizationId, currency, reviewer, canDecide, authenticated = false, initialView = "Carga" }: {
  organizationId: string; currency: string; reviewer: string; canDecide: boolean; authenticated?: boolean; initialView?: WorkspaceView;
}) {
  const { t, locale, timeZone } = useRegional();
  const dateTime = new Intl.DateTimeFormat(locale, { timeZone, dateStyle: "short", timeStyle: "short" });
  const key = reconciliationKey(organizationId);
  const uploadKey = `${key}:uploads`;
  const batches = JSON.parse(useSyncExternalStore(subscribeToReconciliation, () => localStorage.getItem(key) ?? empty, () => empty)) as Batch[];
  const uploads = JSON.parse(useSyncExternalStore(subscribeToReconciliation, () => localStorage.getItem(uploadKey) ?? empty, () => empty)) as UploadEntry[];
  const [view, setView] = useState<WorkspaceView>(initialView);
  const [payments, setPayments] = useState<Source | null>(null);
  const [operations, setOperations] = useState<Source | null>(null);
  const [batchId, setBatchId] = useState("");
  const [selected, setSelected] = useState("");
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("");
  const [notice, setNotice] = useState("");
  const [filterCurrency, setFilterCurrency] = useState("");
  const [filterDate, setFilterDate] = useState("");
  const [filterCustomer, setFilterCustomer] = useState("");
  const [rates, setRates] = useState<Rates>({ MXN: 1 });
  const [reading, setReading] = useState(false);
  const [pickerVersion, setPickerVersion] = useState(0);
  const batch = batches.find(({ id }) => id === batchId) ?? batches[0];
  const result = batch?.results.find((item) => item.key === selected);
  const money = (amount: number, unit = currency) => new Intl.NumberFormat(locale, { style: "currency", currency: unit }).format(amount / 100);
  const matching = batch?.results.filter((item) => matchesCase(item, {
    currency: filterCurrency, date: filterDate, customer: filterCustomer, query: search,
  })) ?? [];
  const visible = matching.filter((item) => !filter || item.status === filter || classification(item) === filter);
  const amount = (record?: RecordEntry) => record?.cents == null ? "—" : money(record.cents, record.currency);
  function difference(item: Result) {
    const { payment, operation } = item;
    if (payment?.cents == null || operation?.cents == null) return "—";
    if (!payment.currency || payment.currency !== operation.currency) return t("Monedas distintas");
    return money(payment.cents - operation.cents, payment.currency);
  }
  function persist(next: Batch[]) {
    localStorage.setItem(key, JSON.stringify(next));
    window.dispatchEvent(new Event(reconciliationChanged));
  }

  function completeUpload(entry: Omit<UploadEntry, "reviewer">, records: RecordEntry[]) {
    setNotice("");
    const setSource = entry.source === "SOURCE_A" ? setOperations : setPayments;
    setSource(entry.ready ? { name: entry.filename, records } : null);
    try {
      const recent = JSON.parse(localStorage.getItem(uploadKey) ?? empty) as UploadEntry[];
      localStorage.setItem(uploadKey, JSON.stringify([{ ...entry, reviewer }, ...recent]));
      window.dispatchEvent(new Event(reconciliationChanged));
    } catch {
      setNotice("No se pudo guardar el historial en este navegador.");
    }
  }

  function run() {
    if (!payments || !operations || reading) return;
    const entry = {
      id: crypto.randomUUID(), date: new Date().toISOString(),
      payments: payments.name, operations: operations.name,
      reviewer, rates, paymentRecords: payments.records,
      operationRecords: operations.records,
      results: reconcile(payments.records, operations.records, rates),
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
    const status = canDecide ? data.get("status") as Status : result.status;
    const note = String(data.get("note") ?? "").trim();
    if ((canDecide && !decisions.includes(status)) || !note) return;
    const operationLine = Number(data.get("operation"));
    const operation = data.has("operation") && operationLine !== result.operation?.line ? batch.operationRecords?.find((item) => item.line === operationLine) : result.operation;
    if (canDecide && status === "Conciliada" && (!result.payment?.id || !operation?.id || !operation.date || !operation.cents ||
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

  function correct(event: FormEvent<HTMLFormElement>, side: "payment" | "operation") {
    event.preventDefault();
    const current = result?.[side];
    if (!batch || !result || !current || !canDecide) return;
    const data = new FormData(event.currentTarget);
    const normalized = normalizeRecord(Object.fromEntries(financialColumns.map((key) => [key, String(data.get(key) ?? "")])), current.line, true, side === "payment" ? "SOURCE_B" : "SOURCE_A");
    if (normalized.issues?.length) { setNotice(`Campos inválidos: ${normalized.issues.join(", ")}.`); return; }
    const correction = { ...normalized, original: current.original };
    const status = "Pendiente de revisión" as const;
    const updated = { ...result, [side]: correction, status, history: [...result.history, {
      date: new Date().toISOString(), status, note: `${reviewer} · Corrección: ${String(data.get("nota") ?? "").trim()} · ${JSON.stringify(normalized.original)}`,
    }] };
    try {
      persist(batches.map((item) => item.id === batch.id ? { ...item, results: item.results.map((row) => row.key === result.key ? updated : row) } : item));
      setNotice("Corrección guardada. El registro original sigue disponible.");
    } catch { setNotice("No se pudo guardar la revisión."); }
  }

  function openBatch(id: string) {
    setBatchId(id);
    setSelected("");
    setFilter("");
    setFilterCurrency("");
    setFilterDate("");
    setFilterCustomer("");
    setSearch("");
    setNotice("");
    setView("Resultados");
  }

  const filters = batch && <div className="recon-filters">
    <input aria-label={t("Buscar por ID o referencia")} placeholder={t("Buscar por ID o referencia")} value={search} onChange={(event) => setSearch(event.target.value)} />
    <select aria-label={t("Filtrar por estado")} value={filter} onChange={(event) => setFilter(event.target.value)}><option value="">{t("Todos los estados")}</option>{[...new Set(batch.results.flatMap((item) => [classification(item), item.status]))].map((status) => <option key={status} value={status}>{t(status)}</option>)}</select>
    <input type="date" aria-label="Fecha de operación" value={filterDate} onChange={(event) => setFilterDate(event.target.value)} />
    <select aria-label="Moneda" value={filterCurrency} onChange={(event) => setFilterCurrency(event.target.value)}><option value="">{t("Todas las monedas")}</option>{currencies.map((unit) => <option key={unit}>{unit}</option>)}</select>
    <input aria-label="Identificador del cliente" placeholder="ID del cliente" value={filterCustomer} onChange={(event) => setFilterCustomer(event.target.value)} />
  </div>;

  return <div className="page reconciliation-workspace">
    {initialView !== "Indicadores" && <section className="welcome"><div><h1><T s={initialView === "Reportes" ? "Reportes" : "Procesar conciliación"} /></h1>{initialView !== "Reportes" && <p><T s="Carga archivos, compara los registros y da seguimiento a cada excepción." /></p>}</div></section>}
    {initialView !== "Indicadores" && initialView !== "Reportes" && <div className="recon-tabs" aria-label="Vistas de conciliación">
      {views.map((item) => <button key={item} disabled={reading} aria-pressed={view === item} onClick={() => { setView(item); setNotice(""); setSelected(""); }}>{t(item)}</button>)}
    </div>}
    {view === "Carga" && <section className="card management-card">
      <h2><T s="Cargar pagos y operaciones" /></h2>
      <p>CSV o Excel (.xlsx), hasta 2 MB por archivo. Encabezados: <code>id_transaccion, {financialColumns.slice(1).join(", ")}</code></p>
      <p>Monedas: MXN, ARS y COP. Estados admitidos: {paymentStates.join(", ")}.</p>
      <p>Fuente A: la referencia bancaria es opcional. Fuente B: la factura y el cliente son opcionales.</p>
      {(operations || payments) && <p role="status">Fuente A: {operations?.name ?? "pendiente"} · Fuente B: {payments?.name ?? "pendiente"}</p>}
      <div className="recon-grid">
        <SourceUpload key={`A:${pickerVersion}`} source="SOURCE_A" authenticated={authenticated} disabled={reading} onBusy={setReading} onReset={() => setOperations(null)} onComplete={completeUpload} />
        <SourceUpload key={`B:${pickerVersion}`} source="SOURCE_B" authenticated={authenticated} disabled={reading} onBusy={setReading} onReset={() => setPayments(null)} onComplete={completeUpload} />
      </div>
      <fieldset className="recon-rates">
        <legend><T s="Tasas de cambio de prueba · MXN por unidad" /></legend>
        {currencies.map((unit) => <label key={unit}>{unit}<input type="number" min="0" step="any" value={rates[unit] ?? ""} readOnly={unit === "MXN"} onChange={(event) => {
          const value = event.target.valueAsNumber;
          setRates((current) => ({ ...current, [unit]: Number.isFinite(value) && value > 0 ? value : undefined }));
        }} /></label>)}
      </fieldset>
      <div className="member-actions">
        {!authenticated && <button className="secondary-btn" disabled={reading} onClick={() => {
          setPickerVersion((current) => current + 1);
          setPayments({ name: "Pagos de ejemplo", records: parseRecords(demoPayments, true) });
          setOperations({ name: "Operaciones de ejemplo", records: parseRecords(demoOperations, true) });
          setNotice("");
        }}><T s="Usar datos de prueba" /></button>}
        <button className="primary" disabled={!payments || !operations || !!reading} onClick={run}><Play /><T s="Ejecutar conciliación" /></button>
      </div>
    </section>}
    {view === "Historial" && <section className="card management-card">
      <h2><T s="Historial de cargas" /></h2>
      <p>Actividad registrada en este navegador.</p>
      {!uploads.length && <p><T s="Todavía no has procesado archivos en esta organización." /></p>}
      <ul className="team-list">{uploads.map((item) => <li key={item.id}>
        <div>
          <strong>{item.filename}{item.sheet ? ` · ${item.sheet}` : ""}</strong>
          <p><T s={sourceLabels[item.source]} /> · {item.reviewer} · {dateTime.format(new Date(item.date))}</p>
          <p>{item.destination} · {item.ready ? "Completada" : "Con errores"} · {item.message}</p>
          <UploadIssues issues={item.issues} />
        </div>
      </li>)}</ul>
      {batches.length > 0 && <h3>Procesos de conciliación</h3>}
      <ul className="team-list">{batches.map((item) => <li key={item.id}>
        <div><strong>Fuente A · {item.operations} / Fuente B · {item.payments}</strong><p>{dateTime.format(new Date(item.date))} · {item.reviewer ?? "—"} · {item.results.length} <T s="casos" /> · {summarize(item.results).matched} conciliados</p></div>
        <button className="text-btn" onClick={() => openBatch(item.id)}><T s="Ver resultados" /></button>
      </li>)}</ul>
    </section>}
    {view === "Resultados" && (!batch ? <section className="card management-card"><h2><T s="Sin resultados" /></h2><p><T s="Procesa una carga para consultar las coincidencias y diferencias." /></p></section> :
      result ? <section className="card management-card">
        <button className="text-btn" onClick={() => { setSelected(""); setNotice(""); }}><ArrowLeft /><T s="Volver a resultados" /></button>
        <h2><T s="Detalle del caso" /></h2><p><strong>{t(classification(result))} · {t(result.status)}</strong> · {t(result.reason)}</p>
        {result.status !== "Conciliada" && <ReviewAnalysis key={result.key} result={result} repeated={batch.results.filter((item) => item.status === result.status).length} />}
        <div className="recon-grid">
          {([["Pago recibido", result.payment, "payment"], ["Operación registrada", result.operation, "operation"]] as const).map(([label, record, side]) => <section className="recon-box" key={label}>
            <h3>{t(label)}</h3>
            {record ? <dl className="settings-details">
              <div><dt>ID</dt><dd>{record.id || t("Sin ID")}</dd></div>
              <div><dt><T s="Referencia" /></dt><dd>{record.reference || t("Sin referencia")}</dd></div>
              <div><dt><T s="Fecha" /></dt><dd>{record.date || t("Inválida o vacía")}</dd></div>
              <div><dt><T s="Importe" /></dt><dd>{record.cents === null ? t("Inválido o vacío") : money(record.cents, record.currency)}</dd></div>
              <div><dt>Factura</dt><dd>{record.invoice || "—"}</dd></div>
              <div><dt><T s="Cliente" /></dt><dd>{record.customer || "—"}</dd></div>
              <div><dt><T s="Estado en origen" /></dt><dd>{record.paymentStatus || "—"}</dd></div>
            </dl> : <p><T s="No hay un registro asociado." /></p>}
            {record?.original && <details><summary><T s="Ver registro original" /></summary><dl className="settings-details">{Object.entries(record.original).map(([field, value]) => <div key={field}><dt>{field}</dt><dd>{value || "—"}</dd></div>)}</dl></details>}
            {canDecide && record && <details><summary><T s="Corregir datos" /></summary>
              <form className="management-form" onSubmit={(event) => correct(event, side)}>
                {Object.entries({ id: record.id, factura: record.invoice, fecha: record.date, importe: record.cents === null ? "" : String(record.cents / 100), moneda: record.currency, cliente: record.customer, referencia: record.reference, estado: record.paymentStatus })
                  .map(([field, value]) => <label key={field}>{field}<input name={field} defaultValue={value ?? ""} required={side === "operation" ? field !== "referencia" : !["factura", "cliente"].includes(field)} maxLength={120} /></label>)}
                <label><T s="Observación" /><textarea name="nota" required maxLength={500} /></label>
                <button className="primary"><T s="Guardar corrección" /></button>
              </form>
            </details>}
          </section>)}
        </div>
        <div className="recon-grid">
          <section><h3><T s="Historial del caso" /></h3><ol className="recon-history">{result.history.map((item, index) => <li key={index}><strong>{t(item.status)}</strong><small>{dateTime.format(new Date(item.date))}</small><p>{t(item.note)}</p></li>)}</ol></section>
          <form className="management-form recon-review" onSubmit={review}>
            <h3><T s="Registrar revisión manual" /></h3>
            {canDecide && result.payment && batch.operationRecords && <label>Operación asociada
              <select name="operation" defaultValue={result.operation?.line ?? ""} key={result.operation?.line ?? "none"}>
                <option value="">{t("Sin asociar")}</option>
                {batch.operationRecords.filter((item) => item.id).map((item) => <option value={item.line} key={item.line}>{item.id} · {item.reference} · fila {item.line}</option>)}
              </select>
            </label>}
            {canDecide && <label><T s="Decisión" /><select name="status" defaultValue="Pendiente de revisión" key={result.status}><option value="Pendiente de revisión"><T s="Enviar a revisión" /></option><option value="Conciliada"><T s="Aprobar conciliación" /></option><option value="Rechazada"><T s="Rechazar conciliación" /></option></select></label>}
            <label><T s="Motivo" /><textarea name="note" required maxLength={500} rows={3} /></label>
            <button className="primary"><T s="Guardar revisión" /></button>
          </form>
        </div>
      </section> : <section className="card management-card">
        <h2><T s="Resultados de conciliación" /></h2>
        <p>{batch.payments} · {batch.operations} · {batch.results.length} <T s="casos" /></p>
        <div className="recon-stats">{statuses.map((status) => <button key={status} aria-pressed={filter === status} onClick={() => setFilter(filter === status ? "" : status)}><strong>{matching.filter((item) => item.status === status).length}</strong>{t(status)}</button>)}</div>
        {filters}
        <div className="table-wrap"><table><thead><tr><th><T s="Pago" /></th><th><T s="Operación" /></th><th><T s="Importe recibido" /></th><th><T s="Importe esperado" /></th><th><T s="Diferencia" /></th><th><T s="Estado" /></th><th><T s="Motivo del motor" /></th><th><T s="Detalle" /></th></tr></thead>
          <tbody>{visible.map((item) => <tr key={item.key}><td>{item.payment?.id || "—"}</td><td>{item.operation?.id || "—"}</td><td>{amount(item.payment)}</td><td>{amount(item.operation)}</td><td>{difference(item)}</td><td>{t(classification(item))} · {t(item.status)}</td><td>{t(item.reason)}</td><td><button className="text-btn" onClick={() => { setSelected(item.key); setNotice(""); }}><T s="Abrir caso" /></button></td></tr>)}</tbody>
        </table></div>
        {!visible.length && <p><T s="No hay casos para esos filtros." /></p>}
      </section>)}
    {view === "Indicadores" && <ActivitySummary batches={batches} />}
    {view === "Reportes" && <OperationReports batches={batches} />}
    {notice && <p className="save-message" role="status">{t(notice)}</p>}
  </div>;
}

function ReviewAnalysis({ result, repeated }: { result: Result; repeated: number }) {
  const { t } = useRegional();
  const priority = ["Duplicada", "Rechazada", "Diferencia de importe", "Pago parcial"].includes(result.status) ? "Alta" : "Normal";
  return <section className="recon-box recon-analysis">
    <h3>{t("Análisis de discrepancia")}</h3>
    <p>{t("Análisis de Gemini pendiente de conexión con el backend.")}</p>
    <dl className="settings-details">
      <div><dt>{t("Explicación del motor local")}</dt><dd>{t(result.reason)}</dd></div>
      <div><dt>{t("Patrón del lote")}</dt><dd>{repeated} {t("casos con el mismo estado")}</dd></div>
      <div><dt>{t("Prioridad sugerida")}</dt><dd>{t(priority)}</dd></div>
      <div><dt>{t("Acción sugerida")}</dt><dd>{t(result.status === "Duplicada"
        ? "Comprueba si el identificador o la referencia se registró más de una vez."
        : "Compara los registros originales y verifica factura, referencia, fecha e importe antes de decidir.")}</dd></div>
    </dl>
    <p>{t("Requiere revisión humana.")}</p>
  </section>;
}
