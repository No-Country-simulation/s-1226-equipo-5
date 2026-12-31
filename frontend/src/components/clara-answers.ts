import { statuses, type Batch, type RecordEntry, type Result } from "./reconciliation";
import { translate } from "./translations";

type Answer = { summary: string; details?: string[] };
const normalize = (value: string) => value.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
const words = (value: string) => normalize(value).match(/[\p{L}\p{N}]+/gu)?.join(" ") ?? "";

/** Responde consultas sobre los lotes de la organización disponibles en el navegador. */
export function answerClara(question: string, batches: Batch[], currency: string, locale = "es-419", timeZone = "America/Caracas"): Answer {
  const t = (value: string, count?: number) => translate(locale, value).replace("{count}", String(count ?? ""));
  const date = (value: string) => new Date(value).toLocaleString(locale, { timeZone });
  const latest = batches[0];
  if (!latest) return { summary: t("Todavía no hay cargas procesadas para esta organización.") };
  const money = new Intl.NumberFormat(locale, { style: "currency", currency });
  const describe = (record: RecordEntry) => `${record.id || t("Sin ID")} · ${record.reference || t("Sin referencia")} · ${record.date || t("Sin fecha válida")} · ${record.cents === null ? t("Sin importe válido") : money.format(record.cents / 100)}`;
  const query = normalize(question);
  const queryWords = ` ${words(question)} `;
  const matches = (item: Result) => [item.payment?.id, item.payment?.reference, item.operation?.id, item.operation?.reference]
    .some((value) => value && words(value) && queryWords.includes(` ${words(value)} `));
  const matchingBatch = batches.find((batch) => batch.results.some(matches));
  if (matchingBatch) {
    const cases = matchingBatch.results.filter(matches);
    return {
      summary: `${t("Casos encontrados: {count}", cases.length)} · ${matchingBatch.payments}`,
      details: cases.slice(0, 5).flatMap((item) => [
        `${t(item.status)}. ${t(item.reason)}`,
        ...(item.payment ? [`${t("Pago")}: ${describe(item.payment)}`] : []),
        ...(item.operation ? [`${t("Operación")}: ${describe(item.operation)}`] : []),
        ...item.history.map((entry) => `${date(entry.date)} · ${t(entry.status)} · ${t(entry.note)}`),
      ]),
    };
  }
  if (/\b[a-z]+[-/]\d+\b/.test(query)) return { summary: t("No encontré ese ID o referencia en las cargas de esta organización.") };
  if (/factura|fatura|invoice|outstanding|recordatorio|reminder|pendient|pendente/.test(query)) {
    const conciliadas = new Set(latest.results.filter((item) => item.status === "Conciliada").map((item) => item.operation?.line));
    const operations = latest.operationRecords ?? latest.results.flatMap((item) => item.operation ? [item.operation] : []);
    const pending = [...new Map(operations.map((item) => [item.line, item])).values()].filter((item) => !conciliadas.has(item.line));
    return { summary: t("Operaciones pendientes: {count}. Los archivos no incluyen fechas de vencimiento.", pending.length), details: pending.slice(0, 8).map(describe) };
  }
  if (/historial|historico|history|registr|revision|revisao|review/.test(query)) {
    return { summary: t("Cargas registradas: {count}. Indícame un ID o una referencia para ver el historial del caso.", batches.length), details: batches.slice(0, 5).map((item) => `${date(item.date)} · ${item.payments} · ${item.results.length} ${t("casos")}`) };
  }
  if (/concili|anomal|duplicat|duplicad|diferenc|mismatch/.test(query)) {
    return { summary: t("Casos de la última carga: {count}", latest.results.length), details: statuses.map((status) => `${t(status)}: ${latest.results.filter((item) => item.status === status).length}`) };
  }
  if (/pago|pagamento|payment|verifi|check/.test(query)) {
    const payments = latest.results.filter((item) => item.payment);
    return { summary: t("Pagos de la última carga: {count}. Indícame un ID o una referencia para verificar un pago.", payments.length), details: payments.slice(0, 8).map((item) => `${describe(item.payment!)} · ${t(item.status)}`) };
  }
  return { summary: t("Puedo consultar pagos, conciliaciones, operaciones pendientes e historial. Escribe un ID o una referencia.") };
}
