export type RecordEntry = { line: number; id: string; reference: string; date: string; cents: number | null };
export type Status = "Conciliada" | "Sin correspondencia" | "Duplicada" | "Diferencia de importe" | "Diferencia de fecha" | "Incompleta" | "Pendiente de revisión";
export type Result = { key: string; status: Status; reason: string; payment?: RecordEntry; operation?: RecordEntry; history: { date: string; status: Status; note: string }[] };
export type Batch = { id: string; date: string; payments: string; operations: string; operationRecords?: RecordEntry[]; results: Result[] };
export const reconciliationKey = (organizationId: string) => `nexo:reconciliation:${organizationId}`;

export const statuses: Status[] = ["Conciliada", "Sin correspondencia", "Duplicada", "Diferencia de importe", "Diferencia de fecha", "Incompleta", "Pendiente de revisión"];

function csvRows(input: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [], cell = "", quoted = false;
  for (let i = 0; i < input.length; i++) {
    const char = input[i];
    if (char === '"') {
      if (quoted && input[i + 1] === '"') { cell += '"'; i++; }
      else quoted = !quoted;
    } else if (!quoted && (char === "," || char === "\n")) {
      row.push(cell.trim());
      cell = "";
      if (char === "\n") { rows.push(row); row = []; }
    } else cell += char;
  }
  if (quoted) throw new Error("El CSV contiene un campo entre comillas sin cerrar.");
  if (row.length || cell.trim()) rows.push([...row, cell.trim()]);
  return rows;
}

function validDate(value: string) {
  const date = new Date(value);
  return /^\d{4}-\d{2}-\d{2}$/.test(value) && Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value;
}

export function parseRecords(csv: string): RecordEntry[] {
  const [header = [], ...rows] = csvRows(csv.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n"));
  const indexes = ["id", "referencia", "fecha", "importe"].map((key) => header.findIndex((column) => column.toLowerCase() === key));
  if (indexes.some((index) => index < 0)) throw new Error("El CSV debe incluir id, referencia, fecha e importe.");
  const entries = rows.flatMap((row, i) => {
    if (row.every((value) => !value)) return [];
    const [id, reference, date, amount] = indexes.map((index) => row[index] ?? "");
    const cents = /^\d{1,12}(?:\.\d{1,2})?$/.test(amount) ? Math.round(Number(amount) * 100) : null;
    return [{ line: i + 2, id, reference: reference.toUpperCase(), date: validDate(date) ? date : "", cents }];
  });
  if (!entries.length) throw new Error("El CSV no contiene registros.");
  if (entries.length > 2000) throw new Error("El límite es de 2.000 registros por archivo.");
  return entries;
}

const incomplete = (entry: RecordEntry) => !entry.id || !entry.reference || !entry.date || entry.cents === null || entry.cents <= 0;
const paymentKey = (entry: RecordEntry) => JSON.stringify([entry.reference, entry.date, entry.cents]);

export function reconcile(payments: RecordEntry[], operations: RecordEntry[]): Result[] {
  const results: Result[] = [];
  const seenIds = new Set<string>();
  const seenPayments = new Set<string>();
  const used = new Set<number>();
  const referenced = new Set<number>();
  const now = new Date().toISOString();
  function record(status: Status, reason: string, payment?: RecordEntry, operation?: RecordEntry) {
    results.push({ key: crypto.randomUUID(), status, reason, payment, operation, history: [{ date: now, status, note: reason }] });
  }
  const operationIds = new Map<string, number>();
  for (const operation of operations) operationIds.set(operation.id, (operationIds.get(operation.id) ?? 0) + 1);
  const valid = operations.filter((entry) => !incomplete(entry) && operationIds.get(entry.id) === 1);
  for (const payment of payments) {
    if (incomplete(payment)) {
      record("Incompleta", "El pago tiene campos obligatorios vacíos o inválidos.", payment);
      continue;
    }
    const candidates = valid.filter((operation) => operation.reference === payment.reference);
    if (seenIds.has(payment.id) || seenPayments.has(paymentKey(payment))) {
      record("Duplicada", "Ya se recibió un pago con el mismo ID o con la misma referencia, fecha e importe.", payment, candidates.length === 1 ? candidates[0] : undefined);
      continue;
    }
    seenIds.add(payment.id);
    seenPayments.add(paymentKey(payment));
    const exact = candidates.filter((item) => item.date === payment.date && item.cents === payment.cents);
    const operation = exact.length === 1 ? exact[0] : candidates.length === 1 ? candidates[0] : undefined;
    candidates.forEach((item) => referenced.add(item.line));
    if (!candidates.length) {
      const possible = valid.filter((item) => item.date === payment.date && item.cents === payment.cents && !used.has(item.line));
      if (possible.length === 1) referenced.add(possible[0].line);
      record(possible.length ? "Pendiente de revisión" : "Sin correspondencia",
        possible.length ? "Hay coincidencia por fecha e importe, pero la referencia es distinta." : "No se encontró una operación válida con la misma referencia, ni una candidata por fecha e importe.", payment, possible.length === 1 ? possible[0] : undefined);
    } else if (!operation || used.has(operation.line)) {
      record("Pendiente de revisión", "La referencia tiene varias candidatas o la operación ya está conciliada.", payment, operation);
    } else if (operation.cents === payment.cents && operation.date === payment.date) {
      used.add(operation.line);
      record("Conciliada", "Coinciden referencia, importe y fecha.", payment, operation);
    } else if (operation.cents !== payment.cents && operation.date !== payment.date) {
      record("Pendiente de revisión", "La referencia coincide, pero difieren el importe y la fecha.", payment, operation);
    } else if (operation.cents !== payment.cents) {
      record("Diferencia de importe", "La referencia y la fecha coinciden, pero el importe es distinto.", payment, operation);
    } else {
      record("Diferencia de fecha", "La referencia y el importe coinciden, pero la fecha es distinta.", payment, operation);
    }
  }
  for (const operation of operations) {
    if (incomplete(operation)) record("Incompleta", "La operación tiene campos obligatorios vacíos o inválidos.", undefined, operation);
    else if (operationIds.get(operation.id)! > 1) record("Duplicada", "El ID de la operación se repite en el archivo.", undefined, operation);
    else if (!referenced.has(operation.line)) record("Sin correspondencia", "No se encontró un pago asociado a la operación.", undefined, operation);
  }
  return results;
}

export const demoPayments = `id,referencia,fecha,importe
P-101,F-101,2026-12-10,24850.00
P-102,F-102,2026-12-10,8420.50
P-103,F-103,2026-12-09,46200.00
P-104,F-101,2026-12-10,24850.00
P-105,F-999,2026-12-11,120.00
P-106,,2026-12-11,280.00
P-107,F-OTRA,2026-12-10,12680.00`;

export const demoOperations = `id,referencia,fecha,importe
O-101,F-101,2026-12-10,24850.00
O-102,F-102,2026-12-10,8500.00
O-103,F-103,2026-12-10,46200.00
O-104,F-104,2026-12-10,12680.00`;
