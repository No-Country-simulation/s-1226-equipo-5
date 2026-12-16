import type { Batch, Result } from "./reconciliation";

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

export function classifyActivity(batches: Batch[], period: ActivityPeriod, anchor: string) {
  const days = periodDays(period, anchor).map((date) => ({ date, total: 0 }));
  const byDate = new Map(days.map((day) => [day.date, day]));
  const breakdown = new Map<Result["status"], number>();
  const currencies = new Map<string, number>();
  const totals = { Casos: 0, "Pagos registrados": 0, "Pagos conciliados": 0, "Operaciones sin pago": 0 };
  for (const { result } of latestCases(batches)) {
    const source = result.payment ?? result.operation;
    const day = byDate.get(source?.date ?? "");
    if (!day) continue;
    day.total++;
    totals.Casos++;
    if (result.payment) totals["Pagos registrados"]++;
    else totals["Operaciones sin pago"]++;
    if (result.payment && result.status === "Conciliada") totals["Pagos conciliados"]++;
    breakdown.set(result.status, (breakdown.get(result.status) ?? 0) + 1);
    if (source?.currency) currencies.set(source.currency, (currencies.get(source.currency) ?? 0) + 1);
  }
  return { days, totals, breakdown: [...breakdown], currencies: [...currencies] };
}
