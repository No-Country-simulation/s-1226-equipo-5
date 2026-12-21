"use client";

import { useState } from "react";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { classifyActivity, activityPeriods, localDate, type ActivityPeriod } from "./activity-summary-data";
import { type Batch } from "./reconciliation";
import { useRegional } from "./regional";

export function ActivitySummary({ batches }: { batches: Batch[] }) {
  const { t, locale, timeZone } = useRegional();
  const [period, setPeriod] = useState<ActivityPeriod>("Semana");
  const [anchor, setAnchor] = useState("");
  const currentDate = anchor || localDate(new Date(), timeZone);
  const { days, totals, breakdown, currencies } = classifyActivity(batches, period, currentDate);
  const number = new Intl.NumberFormat(locale);
  const date = new Intl.DateTimeFormat(locale, { timeZone: "UTC", day: "numeric", month: "short" });
  const formatDate = (day: string) => date.format(new Date(`${day}T00:00:00Z`));
  const series = days.map((day) => ({ label: formatDate(day.date), total: day.total }));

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
      <div className="recon-metrics">
        {Object.entries(totals).map(([label, value]) => (
          <div className="recon-box" key={label}><span>{t(label)}</span><strong>{number.format(value)}</strong></div>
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
            {!!currencies.length && <><h3>{t("Distribución por moneda")}</h3>
              <ul className="activity-breakdown">{currencies.map(([unit, count]) => <li key={unit}><span>{unit}</span><strong>{number.format(count)}</strong></li>)}</ul>
            </>}
          </section>
        </div>
      )}
    </section>
  );
}
