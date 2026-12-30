"use client";

import { useState } from "react";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { classifyActivity, activityPeriods, lastRecordDate, localDate, type ActivityPeriod } from "./activity-summary-data";
import { classification, currencies as supportedCurrencies, statuses, type Batch } from "./reconciliation";
import { useRegional } from "./regional";

export function ActivitySummary({ batches }: { batches: Batch[] }) {
  const { t, locale, timeZone } = useRegional();
  const [period, setPeriod] = useState<ActivityPeriod>("Semana");
  const [anchor, setAnchor] = useState("");
  const [currency, setCurrency] = useState("");
  const [status, setStatus] = useState("");
  const [customer, setCustomer] = useState("");
  const currentDate = anchor || lastRecordDate(batches) || localDate(new Date(), timeZone);
  const { days, totals, breakdown, currencies, cases, metrics } = classifyActivity(batches, period, currentDate, { currency, status, customer });
  const number = new Intl.NumberFormat(locale);
  const percent = new Intl.NumberFormat(locale, { style: "percent", maximumFractionDigits: 1 });
  const date = new Intl.DateTimeFormat(locale, { timeZone: "UTC", day: "numeric", month: "short" });
  const formatDate = (day: string) => date.format(new Date(`${day}T00:00:00Z`));
  const series = days.map((day) => ({ label: formatDate(day.date), total: day.total, reconciled: day.reconciled }));
  const distribution = supportedCurrencies.map((unit) => ({ unit, total: currencies.get(unit) ?? 0 }));
  const indicators: [string, string][] = [
    ["Transacciones procesadas", number.format(metrics.processed)],
    ["Porcentaje conciliado", percent.format(metrics.percentage)],
    ["Discrepancias", number.format(metrics.discrepancies)],
    ["Pendientes", number.format(metrics.pending)],
    ["Duplicados", number.format(metrics.duplicates)],
    ["Pagos parciales", number.format(metrics.partials)],
  ];

  return (
    <section className="card management-card activity-summary">
      <div className="activity-summary-heading">
        <div>
          <h2>{t("Actividad por período")}</h2>
          <p>{formatDate(days[0].date)}{days.length > 1 ? ` – ${formatDate(days.at(-1)!.date)}` : ""} · {t("Según la fecha del registro")}</p>
        </div>
        <label>{t("Fecha de referencia")} <input type="date" min="1900-01-01" max="9999-12-31" value={currentDate} onChange={(event) => {
          if (event.target.validity.valid) setAnchor(event.target.value);
        }} /></label>
      </div>
      <div className="recon-tabs" aria-label={t("Período del resumen")}>
        {activityPeriods.map((item) => (
          <button key={item} type="button" aria-pressed={period === item} onClick={() => setPeriod(item)}>{t(item)}</button>
        ))}
      </div>
      <div className="recon-filters">
        <select aria-label={t("Moneda")} value={currency} onChange={(event) => setCurrency(event.target.value)}>
          <option value="">{t("Todas las monedas")}</option>{supportedCurrencies.map((unit) => <option key={unit}>{unit}</option>)}
        </select>
        <select aria-label={t("Filtrar por estado")} value={status} onChange={(event) => setStatus(event.target.value)}>
          <option value="">{t("Todos los estados")}</option>{statuses.map((item) => <option key={item} value={item}>{t(item)}</option>)}
        </select>
        <input aria-label={t("Identificador del cliente")} placeholder={t("ID del cliente")} value={customer} onChange={(event) => setCustomer(event.target.value)} />
      </div>
      <div className="recon-metrics">
        {indicators.map(([label, value]) => (
          <div className="recon-box" key={label}><span>{t(label)}</span><strong>{value}</strong></div>
        ))}
      </div>
      {!totals.Casos ? <p>{t("No hay operaciones registradas en este período.")}</p> : (
        <div className="recon-grid">
          <section className="recon-box">
            <h3>{t("Evolución de operaciones")}</h3>
            <div style={{ width: "100%", minWidth: 0, height: 170 }}>
              <ResponsiveContainer width="100%" height="100%" minWidth={0}>
                <BarChart data={series} accessibilityLayer>
                  <XAxis dataKey="label" tick={{ fontSize: 10 }} minTickGap={18} />
                  <YAxis allowDecimals={false} width={30} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="total" fill="var(--green)" name={t("Casos")} maxBarSize={44} radius={[4, 4, 0, 0]} isAnimationActive={false} />
                  <Bar dataKey="reconciled" fill="var(--purple)" name={t("Pagos conciliados")} maxBarSize={44} radius={[4, 4, 0, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>
          <section className="recon-box">
            <h3>{t("Operaciones por estado")}</h3>
            <ul className="activity-breakdown">
              {breakdown.map(([status, count]) => <li key={status}>
                <span>{t(status)}</span><strong>{number.format(count)}</strong>
                <progress value={count} max={totals.Casos} aria-label={t(status)} />
              </li>)}
            </ul>
          </section>
          <section className="recon-box">
            <h3>{t("Distribución por moneda")}</h3>
            <div style={{ height: 170, minWidth: 0 }}>
              <ResponsiveContainer width="100%" height="100%" minWidth={0}>
                <BarChart data={distribution} accessibilityLayer>
                  <XAxis dataKey="unit" /><YAxis allowDecimals={false} width={30} /><Tooltip />
                  <Bar dataKey="total" name={t("Transacciones procesadas")} fill="var(--green)" maxBarSize={44} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>
          <section className="recon-box">
            <h3>{t("Resultados de conciliación")} · {number.format(cases.length)}</h3>
            <ul className="team-list">{cases.slice(0, 10).map(({ batch, result }) => {
              const record = result.payment ?? result.operation;
              return <li key={`${batch.id}:${result.key}`}><strong>{record?.id || "—"}</strong><span>{record?.customer || "—"} · {t(classification(result))}</span></li>;
            })}</ul>
            {cases.length > 10 && <p>Muestra de 10 casos. Consulta el listado completo en Reportes.</p>}
          </section>
        </div>
      )}
    </section>
  );
}
