import { classification, type Batch, type Result } from "./reconciliation";

export const activityPeriods = ["Día", "Semana", "Mes"] as const;
export type ActivityPeriod = typeof activityPeriods[number];
export type ReportingPeriod = ActivityPeriod | "Año";

export function localDate(date: Date, timeZone: string) {
  const parts = new Intl.DateTimeFormat("en", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(date);
  return ["year", "month", "day"].map((type) => parts.find((part) => part.type === type)?.value).join("-");
}

export function periodDays(period: ReportingPeriod, anchor: string) {
  const start = new Date(`${anchor}T00:00:00Z`);
  if (period === "Semana") start.setUTCDate(start.getUTCDate() - (start.getUTCDay() + 6) % 7);
  if (period === "Mes") start.setUTCDate(1);
  if (period === "Año") start.setUTCMonth(0, 1);
  const length = period === "Día" ? 1 : period === "Semana" ? 7
    : period === "Año" ? (Date.UTC(start.getUTCFullYear() + 1, 0, 1) - start.getTime()) / 86_400_000
    : new Date(Date.UTC(start.getUTCFullYear(), start.getUTCMonth() + 1, 0)).getUTCDate();
  return Array.from({ length }, (_, offset) => new Date(start.getTime() + offset * 86_400_000).toISOString().slice(0, 10));
}

export function latestCases(batches: Batch[]) {
  const cases: { batch: Batch; result: Result }[] = [];
  const seen = new Set<string>();
  for (const batch of [...batches].sort((a, b) => b.date.localeCompare(a.date))) {
    // Preserve repeated rows inside a batch, but count the newest batch only
    // when the same payment is imported again in another batch.
    const batchKeys = new Set<string>();
    for (const result of batch.results) {
      const source = result.payment ?? result.operation;
      if (!source) continue;
      const key = source.id ? JSON.stringify([!!result.payment, source.customer, source.id, source.date]) : result.key;
      if (seen.has(key)) continue;
      batchKeys.add(key);
      cases.push({ batch, result });
    }
    for (const key of batchKeys) seen.add(key);
  }
  return cases;
}

export type CaseFilters = { date?: string; currency?: string; status?: string; customer?: string; query?: string };

export function lastRecordDate(batches: Batch[]) {
  return batches.reduce((latest, batch) => batch.results.reduce((date, result) => {
    const recorded = (result.payment ?? result.operation)?.date ?? "";
    return recorded > date ? recorded : date;
  }, latest), "");
}

export function matchesCase(result: Result, { date, currency, status, customer, query }: CaseFilters) {
  if (status && result.status !== status && classification(result) !== status) return false;
  return [result.payment, result.operation].some((record) => record &&
    (!date || record.date === date) &&
    (!currency || record.currency === currency) &&
    (!customer?.trim() || record.customer?.includes(customer.trim().toUpperCase())) &&
    (!query?.trim() || [record.id, record.reference, record.invoice].some((value) => value?.includes(query.trim().toUpperCase()))));
}

export function classifyActivity(batches: Batch[], period: ActivityPeriod, anchor: string, filters: CaseFilters = {}) {
  const days = periodDays(period, anchor).map((date) => ({ date, total: 0, reconciled: 0 }));
  const byDate = new Map(days.map((day) => [day.date, day]));
  const breakdown = new Map<Result["status"], number>();
  const currencies = new Map<string, number>();
  const totals = { Casos: 0, "Pagos registrados": 0, "Pagos conciliados": 0, "Operaciones sin pago": 0 };
  const cases = latestCases(batches).filter(({ result }) => {
    const date = (result.payment ?? result.operation)?.date ?? "";
    return byDate.has(date) && matchesCase(result, filters);
  });
  const processed = new Set<string>();
  let discrepancies = 0, pending = 0, duplicates = 0, partials = 0;
  for (const { batch, result } of cases) {
    const source = result.payment ?? result.operation;
    const day = byDate.get(source?.date ?? "")!;
    day.total++;
    totals.Casos++;
    if (result.payment) totals["Pagos registrados"]++;
    else totals["Operaciones sin pago"]++;
    if (result.payment && result.status === "Conciliada") {
      totals["Pagos conciliados"]++;
      day.reconciled++;
    }
    const category = classification(result);
    if (category === "Discrepancia detectada") discrepancies++;
    if (["Posible coincidencia", "Requiere revisión", "Pendiente de conciliación"].includes(category)) pending++;
    if (result.status === "Duplicada") duplicates++;
    if (result.status === "Pago parcial") partials++;
    breakdown.set(result.status, (breakdown.get(result.status) ?? 0) + 1);
    for (const side of ["payment", "operation"] as const) {
      const record = result[side];
      if (!record) continue;
      const key = `${batch.id}:${side}:${record.line}`;
      if (processed.has(key)) continue;
      processed.add(key);
      if (record.currency && (!filters.currency || filters.currency === record.currency)) {
        currencies.set(record.currency, (currencies.get(record.currency) ?? 0) + 1);
      }
    }
  }
  return { days, totals, breakdown: [...breakdown], currencies, cases, metrics: {
    processed: processed.size, percentage: totals["Pagos registrados"] ? totals["Pagos conciliados"] / totals["Pagos registrados"] : 0,
    discrepancies, pending, duplicates, partials,
  } };
}
