"use client";

import { useMemo, useState } from "react";
import { activityPeriods, lastRecordDate, latestCases, localDate, periodDays, type ReportingPeriod } from "./activity-summary-data";
import { exportReport } from "./financial-files";
import { classification, currencies, type Batch, type Result } from "./reconciliation";
import { useRegional } from "./regional";

const reportPeriods = [...activityPeriods, "Año"] as const;
const operationTypes = [
  { label: "Pagos registrados", matches: (result: Result) => !!result.payment },
  { label: "Facturación", matches: (result: Result) => !!result.operation },
  { label: "Facturas sin pago", matches: (result: Result) => !result.payment && !!result.operation },
  { label: "Conciliaciones", matches: (result: Result) => result.status === "Conciliada" },
  { label: "Discrepancias", matches: (result: Result) => classification(result) === "Discrepancia detectada" },
  { label: "Pagos parciales", matches: (result: Result) => result.status === "Pago parcial" },
  { label: "Revisiones manuales", matches: (result: Result) => result.history.length > 1 },
] as const;

function countsBy<T>(items: T[], select: (item: T) => string) {
  const counts = new Map<string, number>();
  for (const item of items) {
    const key = select(item);
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  return [...counts.entries()].sort((a, b) => b[1] - a[1]);
}

export function OperationReports({ batches }: { batches: Batch[] }) {
  const { locale, timeZone, t } = useRegional();
  const [period, setPeriod] = useState<ReportingPeriod>("Mes");
  const [referenceDate, setReferenceDate] = useState("");
  const [kind, setKind] = useState("");
  const [status, setStatus] = useState("");
  const [currency, setCurrency] = useState("");
  const [query, setQuery] = useState("");
  const [exporting, setExporting] = useState(false);
  const [notice, setNotice] = useState("");
  const cases = useMemo(() => latestCases(batches), [batches]);
  const anchor = referenceDate || lastRecordDate(batches) || localDate(new Date(), timeZone);
  const days = periodDays(period, anchor);
  const firstDate = days[0];
  const lastDate = days.at(-1)!;
  const dateFormatter = new Intl.DateTimeFormat(locale, { timeZone: "UTC", dateStyle: "medium" });
  const shortDate = new Intl.DateTimeFormat(locale, { timeZone: "UTC", day: "numeric", month: "short" });
  const month = new Intl.DateTimeFormat(locale, { timeZone: "UTC", month: "short" });
  const time = new Intl.DateTimeFormat(locale, { timeZone, dateStyle: "short", timeStyle: "short" });
  const number = new Intl.NumberFormat(locale);
  const formatDate = (value: string) => dateFormatter.format(new Date(`${value}T00:00:00Z`));
  const dateOf = (result: Result) => (result.payment ?? result.operation)?.date ?? "";
  const formatMoney = (cents: number, unit: string) => new Intl.NumberFormat(locale, {
    style: "currency", currency: unit, currencyDisplay: "code",
  }).format(cents / 100);

  const periodCases = cases.filter(({ result }) => dateOf(result) >= firstDate && dateOf(result) <= lastDate);
  const operationType = operationTypes.find(({ label }) => label === kind);
  const base = periodCases.filter(({ result }) => {
    if (status && result.status !== status) return false;
    return [result.payment, result.operation].some((record) => record &&
      (!currency || record.currency === currency) &&
      (!query.trim() || [record.id, record.customer, record.reference, record.invoice].some((value) => value?.toUpperCase().includes(query.trim().toUpperCase()))));
  });
  const visible = base.filter(({ result }) => !operationType || operationType.matches(result))
    .sort((a, b) => dateOf(b.result).localeCompare(dateOf(a.result)));
  const undated = cases.filter(({ result }) => !dateOf(result)).length;
  const statuses = [...new Set(periodCases.map(({ result }) => result.status))];
  const filteredResults = visible.map(({ result }) => result);
  const seriesDates = period === "Año" ? days.filter((day) => day.endsWith("-01")) : days;
  const trend = new Map(countsBy(filteredResults, (result) => period === "Año" ? dateOf(result).slice(0, 7) : dateOf(result)));
  const maxBar = Math.max(1, ...trend.values());
  const amountsByCurrency = currencies.filter((unit) => !currency || unit === currency).map((unit) => {
    const received = filteredResults.filter((item) => item.payment?.currency === unit);
    const invoices = new Map<string, number>();
    for (const { batch, result } of visible) {
      const invoice = result.operation;
      if (invoice?.currency === unit && invoice.cents != null) invoices.set(`${batch.id}:${invoice.line}`, invoice.cents);
    }
    return {
      unit, payments: received.length, invoices: invoices.size,
      received: received.reduce((total, item) => total + (item.payment?.cents ?? 0), 0),
      expected: [...invoices.values()].reduce((total, value) => total + value, 0),
    };
  });

  async function download(format: "xlsx" | "pdf") {
    setExporting(true);
    setNotice("");
    // Row numbers restart in each import. Allocate unique report line numbers per source and batch.
    const lines = new Map<string, number>();
    const records = visible.map(({ batch, result }) => {
      const withUniqueLine = (side: "payment" | "operation") => {
        const record = result[side];
        if (!record) return undefined;
        const key = `${batch.id}:${side}:${record.line}`;
        if (!lines.has(key)) lines.set(key, lines.size + 1);
        return { ...record, line: lines.get(key)! };
      };
      return { ...result, payment: withUniqueLine("payment"), operation: withUniqueLine("operation") };
    });
    try {
      await exportReport({ id: anchor, date: `${firstDate} – ${lastDate}`, payments: t("Pagos registrados"), operations: t("Operaciones del período"), results: records }, records, format, t);
    } catch { setNotice("No se pudo generar el reporte."); }
    finally { setExporting(false); }
  }

  return <section className="card management-card operation-reports">
    <div className="activity-summary-heading">
      <div><h2>{t("Operaciones del período")}</h2><p>{formatDate(firstDate)}{firstDate !== lastDate && ` – ${formatDate(lastDate)}`} · {t("Según la fecha del registro")}</p></div>
      <label>{t("Fecha de referencia")} <input type="date" min="1900-01-01" max="9999-12-31" value={anchor} onChange={(event) => {
        if (event.target.validity.valid) setReferenceDate(event.target.value);
      }} /></label>
    </div>
    <div className="recon-tabs" aria-label={t("Período del reporte")}>
      {reportPeriods.map((item) => <button key={item} type="button" aria-pressed={period === item} onClick={() => { setPeriod(item); setStatus(""); }}>{t(item)}</button>)}
    </div>
    <div className="recon-filters">
      <select aria-label={t("Tipo de operación")} value={kind} onChange={(event) => setKind(event.target.value)}>
        <option value="">{t("Todos los tipos")}</option>{operationTypes.map(({ label }) => <option key={label} value={label}>{t(label)}</option>)}
      </select>
      <select aria-label={t("Estado")} value={status} onChange={(event) => setStatus(event.target.value)}>
        <option value="">{t("Todos los estados")}</option>{statuses.map((item) => <option key={item} value={item}>{t(item)}</option>)}
      </select>
      <select aria-label={t("Moneda")} value={currency} onChange={(event) => setCurrency(event.target.value)}>
        <option value="">{t("Todas las monedas")}</option>{currencies.map((unit) => <option key={unit}>{unit}</option>)}
      </select>
      <input aria-label={t("Buscar por pago, factura o cliente")} placeholder={t("Buscar por pago, factura o cliente")} value={query} onChange={(event) => setQuery(event.target.value)} />
    </div>
    <div className="recon-metrics">
      {operationTypes.map(({ label, matches }) => <div key={label} className="recon-box">
        <span>{t(label)}</span><strong>{number.format(base.filter(({ result }) => matches(result)).length)}</strong>
      </div>)}
    </div>
    {!!visible.length && <>
      <div className="recon-grid">
        <section className="recon-box">
          <h3>{t(period === "Año" ? "Evolución mensual" : "Evolución de operaciones")}</h3>
          <div className="activity-trend">
            {seriesDates.map((day, index) => {
              const date = new Date(`${day}T00:00:00Z`);
              const label = period === "Año" ? month.format(date) : shortDate.format(date);
              const value = trend.get(period === "Año" ? day.slice(0, 7) : day) ?? 0;
              return <div key={day} className="activity-trend-day" title={`${label} · ${number.format(value)} ${t("casos")}`} role="img" aria-label={`${label}: ${value}`}>
                <span style={{ height: `${value / maxBar * 100}%` }} />
                {(seriesDates.length <= 12 || index % 7 === 0 || index === seriesDates.length - 1) && <small>{period === "Año" ? label : Number(day.slice(-2))}</small>}
              </div>;
            })}
          </div>
        </section>
        <section className="recon-box"><h3>{t("Operaciones por estado")}</h3>
          <ul className="activity-breakdown">{countsBy(filteredResults, (item) => item.status).map(([label, count]) => <li key={label}>
            <span>{t(label)}</span><strong>{number.format(count)}</strong>
            <progress value={count} max={visible.length} aria-label={t(label)} />
          </li>)}</ul>
        </section>
      </div>
      <h3>{t("Importes por moneda")}</h3>
      <div className="recon-grid report-currency-charts">
        {amountsByCurrency.map(({ unit, received, expected }) => <section className="recon-box" key={unit}>
          <h3>{unit}</h3>
          <ul className="activity-breakdown">
            {[["Importe recibido", received], ["Importe esperado", expected]].map(([label, raw]) => {
              const amount = Number(raw);
              return <li key={label}>
                <span>{t(String(label))}</span><strong>{formatMoney(amount, unit)}</strong>
                <progress value={amount} max={Math.max(1, received, expected)} aria-label={`${t(String(label))} ${unit}`} />
              </li>;
            })}
          </ul>
        </section>)}
      </div>
      <div className="table-wrap report-detail">
        <table><thead><tr>{["Moneda", "Pagos registrados", "Facturas incluidas", "Importe recibido", "Importe esperado"].map((heading) => <th key={heading} scope="col">{t(heading)}</th>)}</tr></thead>
          <tbody>{amountsByCurrency.map((item) => <tr key={item.unit}><th scope="row">{item.unit}</th><td>{number.format(item.payments)}</td><td>{number.format(item.invoices)}</td><td>{formatMoney(item.received, item.unit)}</td><td>{formatMoney(item.expected, item.unit)}</td></tr>)}</tbody>
        </table>
      </div>
    </>}
    <div className="activity-summary-heading report-detail">
      <div><h3>{t("Detalle de operaciones")}</h3><p>{number.format(visible.length)} {t("casos")}</p></div>
      <div className="member-actions">{(["xlsx", "pdf"] as const).map((format) => <button type="button" className="primary" key={format} disabled={!visible.length || exporting} onClick={() => void download(format)}>
        {t(format === "xlsx" ? "Descargar Excel" : "Descargar PDF")}
      </button>)}</div>
    </div>
    {!!visible.length && <div className="table-wrap report-detail">
      <table><thead><tr>{["Fecha", "Pago", "Factura", "Cliente", "Importe recibido", "Importe esperado", "Estado", "Motivo y revisiones"].map((heading) => <th key={heading} scope="col">{t(heading)}</th>)}</tr></thead>
        <tbody>{visible.map(({ batch, result }) => {
          const record = result.payment ?? result.operation;
          return <tr key={result.key}>
            <td>{formatDate(dateOf(result))}</td><td>{result.payment?.id || "—"}</td>
            <td>{result.operation?.invoice || result.payment?.invoice || "—"}</td><td>{record?.customer || "—"}</td>
            <td>{result.payment?.cents != null && result.payment.currency ? formatMoney(result.payment.cents, result.payment.currency) : "—"}</td>
            <td>{result.operation?.cents != null && result.operation.currency ? formatMoney(result.operation.cents, result.operation.currency) : "—"}</td>
            <td>{t(classification(result))} · {t(result.status)}</td>
            <td><details><summary>{t("Ver detalle")}</summary>
              <p>{t(result.reason)}</p>
              <p>{t("Fuente A")}: {batch.operations} · {t("Fuente B")}: {batch.payments}</p>
              {([["Pago", result.payment], ["Operación", result.operation]] as const).map(([label, value]) => value && <p key={label}>
                {t(label)} · {value.id || "—"} · {value.date ? formatDate(value.date) : "—"} · {t("Referencia")}: {value.reference || "—"} · {t("Estado en origen")}: {value.paymentStatus || "—"}
              </p>)}
              {result.history.slice(1).map((entry, index) => <p key={index}>{time.format(new Date(entry.date))} · {t(entry.status)} · {entry.note}</p>)}
            </details></td>
          </tr>;
        })}</tbody>
      </table>
    </div>}
    {!visible.length && <p>{t("No hay operaciones para el período y los filtros seleccionados.")}</p>}
    {undated > 0 && <p>{number.format(undated)} {t("casos sin fecha válida quedan fuera de los reportes por período.")}</p>}
    {notice && <p role="status">{t(notice)}</p>}
  </section>;
}
