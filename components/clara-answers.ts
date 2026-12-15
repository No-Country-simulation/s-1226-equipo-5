import { statuses, type Batch, type RecordEntry, type Result } from "./reconciliation";

type Answer = { summary: string; details?: string[] };
const normalize = (value: string) => value.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
const words = (value: string) => normalize(value).match(/[\p{L}\p{N}]+/gu)?.join(" ") ?? "";

export function answerClara(question: string, batches: Batch[], currency: string): Answer {
  const latest = batches[0];
  if (!latest) return { summary: "Todavía no hay cargas procesadas para esta organización. Carga pagos y operaciones en Cargas y resultados y ejecuta la conciliación." };
  const money = new Intl.NumberFormat("es-MX", { style: "currency", currency });
  const describe = (record: RecordEntry) => `${record.id || "Sin ID"} · ${record.reference || "Sin referencia"} · ${record.date || "Sin fecha válida"} · ${record.cents === null ? "Sin importe válido" : money.format(record.cents / 100)}`;
  const query = normalize(question);
  const queryWords = ` ${words(question)} `;
  const matches = (item: Result) => [item.payment?.id, item.payment?.reference, item.operation?.id, item.operation?.reference]
    .some((value) => value && words(value) && queryWords.includes(` ${words(value)} `));
  const matchingBatch = batches.find((batch) => batch.results.some(matches));
  if (matchingBatch) {
    const cases = matchingBatch.results.filter(matches);
    return {
      summary: cases.length === 1 ? `Encontré un caso en la carga «${matchingBatch.payments}».` : `Encontré ${cases.length} casos con ese ID o referencia. Revisa cada resultado.`,
      details: cases.slice(0, 5).flatMap((item) => [
        `${item.status}. ${item.reason}`,
        ...(item.payment ? [`Pago: ${describe(item.payment)}`] : []),
        ...(item.operation ? [`Operación: ${describe(item.operation)}`] : []),
        ...item.history.map(({ date, status, note }) => `${new Date(date).toLocaleString("es-MX")} · ${status} · ${note}`),
      ]),
    };
  }
  if (/\b[a-z]+[-/]\d+\b/.test(query)) return { summary: "No encontré ese ID o referencia en las cargas de esta organización. Revisa cómo aparece en el archivo." };
  if (/factura|recordatorio|pendient/.test(query)) {
    const conciliadas = new Set(latest.results.filter((item) => item.status === "Conciliada").map((item) => item.operation?.line));
    const operations = latest.operationRecords ?? latest.results.flatMap((item) => item.operation ? [item.operation] : []);
    const pending = [...new Map(operations.map((item) => [item.line, item])).values()].filter((item) => !conciliadas.has(item.line));
    return { summary: `En la última carga hay ${pending.length} operaciones sin conciliación confirmada. El archivo no incluye vencimientos, así que no puedo decir cuáles están vencidas.`, details: pending.slice(0, 8).map(describe) };
  }
  if (/historial|registro|revision/.test(query)) {
    return { summary: `Hay ${batches.length} cargas registradas. Indícame un ID o una referencia para ver las revisiones del caso.`, details: batches.slice(0, 5).map((item) => `${new Date(item.date).toLocaleString("es-MX")} · ${item.payments} · ${item.results.length} casos`) };
  }
  if (/concili|anomalia|duplicad|diferencia/.test(query)) {
    return { summary: `La última carga contiene ${latest.results.length} casos.`, details: statuses.map((status) => `${status}: ${latest.results.filter((item) => item.status === status).length}`) };
  }
  if (/pago|verifi/.test(query)) {
    const payments = latest.results.filter((item) => item.payment);
    return { summary: `La última carga contiene ${payments.length} registros de pago. Dame un ID o una referencia para verificar un pago concreto.`, details: payments.slice(0, 8).map((item) => `${describe(item.payment!)} · ${item.status}`) };
  }
  return { summary: "Puedo consultar pagos, resultados de conciliación, operaciones pendientes e historial. Escribe el ID o la referencia tal como aparece en el archivo." };
}
