export const currencies = ["MXN", "ARS", "COP"] as const;
export type Currency = typeof currencies[number];
export type Rates = Partial<Record<Currency, number>>;
export const paymentStates = ["PAGADO", "PENDIENTE", "PARCIAL", "PROCESADO", "RECHAZADO", "CANCELADO"];
export const financialColumns = ["id", "factura", "fecha", "importe", "moneda", "cliente", "referencia", "estado"];
export type FinancialSource = "SOURCE_A" | "SOURCE_B";
export type RecordEntry = {
  line: number; id: string; reference: string; date: string; cents: number | null;
  invoice?: string; currency?: Currency; customer?: string; paymentStatus?: string;
  original?: Record<string, string>; issues?: string[];
};
export type Status = "Conciliada" | "Sin correspondencia" | "Duplicada" | "Diferencia de importe" | "Diferencia de fecha" | "Incompleta" | "Pendiente de revisión" | "Pago parcial" | "Rechazada";
export type Result = { key: string; status: Status; reason: string; payment?: RecordEntry; operation?: RecordEntry; history: { date: string; status: Status; note: string }[] };
export type Batch = { id: string; date: string; payments: string; operations: string; reviewer?: string; rates?: Rates; paymentRecords?: RecordEntry[]; operationRecords?: RecordEntry[]; results: Result[] };
export const reconciliationKey = (organizationId: string) => `nexo:reconciliation:${organizationId}`;

export const statuses: Status[] = ["Conciliada", "Sin correspondencia", "Duplicada", "Diferencia de importe", "Diferencia de fecha", "Incompleta", "Pendiente de revisión", "Pago parcial", "Rechazada"];

export function classification(result: Result) {
  switch (result.status) {
    case "Conciliada": return result.history.length > 1 ? "Conciliada manualmente" : "Conciliada automáticamente";
    case "Pendiente de revisión": return result.payment && result.operation ? "Posible coincidencia" : "Requiere revisión";
    case "Sin correspondencia": return "Pendiente de conciliación";
    case "Incompleta": return "Requiere revisión";
    case "Rechazada": return "Rechazada";
    default: return "Discrepancia detectada";
  }
}

function csvRows(input: string): string[][] {
  const rows: string[][] = [];
  const delimiter = input.split("\n", 1)[0].includes(";") ? ";" : ",";
  let row: string[] = [], cell = "", quoted = false;
  for (let i = 0; i < input.length; i++) {
    const char = input[i];
    if (char === '"') {
      if (quoted && input[i + 1] === '"') { cell += '"'; i++; }
      else quoted = !quoted;
    } else if (!quoted && (char === delimiter || char === "\n")) {
      row.push(cell);
      cell = "";
      if (char === "\n") { rows.push(row); row = []; }
    } else cell += char;
  }
  if (quoted) throw new Error("El CSV contiene un campo entre comillas sin cerrar.");
  if (row.length || cell.trim()) rows.push([...row, cell]);
  return rows;
}

function validDate(value: string) {
  const date = new Date(value);
  return /^\d{4}-\d{2}-\d{2}$/.test(value) && Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value;
}

const clean = (value: string) => value.normalize("NFKC").trim().toUpperCase();
const headerKey = (value: string) => value.normalize("NFD").replace(/\p{Diacritic}/gu, "").trim().toLowerCase();
const columnNames: Record<string, string[]> = {
  id: ["id", "identificador de transaccion", "id_transaccion", "identificador_transaccion", "transaction_id"],
  factura: ["factura", "numero de factura", "numero_factura", "nro_factura", "invoice_number"],
  fecha: ["fecha", "fecha_operacion", "operation_date"], importe: ["importe", "monto", "amount"], moneda: ["moneda", "currency"],
  cliente: ["cliente", "id_cliente", "customer"],
  referencia: ["referencia", "referencia bancaria", "referencia_bancaria", "bank_reference"],
  estado: ["estado", "estado del pago", "estado_pago", "estado_del_pago", "payment_status"],
};

export function normalizeRecord(original: Record<string, string>, line: number, strict = true, source?: FinancialSource): RecordEntry {
  const { id = "", referencia = "", fecha = "", importe = "", factura = "", moneda = "", cliente = "", estado = "" } = original;
  const parts = /^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$/.exec(fecha.trim());
  const date = parts ? `${parts[3]}-${parts[2].padStart(2, "0")}-${parts[1].padStart(2, "0")}` : fecha.trim();
  const amount = importe.trim().replace(",", ".");
  const cents = /^\d{1,12}(?:\.\d{1,2})?$/.test(amount) && Number(amount) > 0 ? Math.round(Number(amount) * 100) : null;
  const currency = currencies.find((item) => item === clean(moneda));
  const paymentStatus = clean(estado);
  const issues = [
    !clean(id) && "id", source !== "SOURCE_A" && !clean(referencia) && "referencia", !validDate(date) && "fecha", cents === null && "importe",
    strict && source !== "SOURCE_B" && !clean(factura) && "factura", strict && !currency && "moneda",
    strict && source !== "SOURCE_B" && !clean(cliente) && "cliente", strict && !paymentStates.includes(paymentStatus) && "estado",
  ].filter((value): value is string => typeof value === "string");
  return { line, id: clean(id), reference: clean(referencia), date: validDate(date) ? date : "", cents,
    invoice: clean(factura), currency, customer: clean(cliente), paymentStatus, original, issues };
}

/** Exige las columnas de entrada y conserva la fila original para informar errores. */
export function parseFinancialRows([header = [], ...rows]: string[][], strict = true, source?: FinancialSource): RecordEntry[] {
  const columns = strict ? financialColumns : ["id", "referencia", "fecha", "importe"];
  const normalizedHeader = header.map(headerKey);
  const indexes = columns.map((key) => normalizedHeader.findIndex((column) => columnNames[key].includes(column)));
  const missing = columns.filter((_, index) => indexes[index] < 0);
  if (missing.length) throw new Error(`Faltan columnas: ${missing.join(", ")}.`);
  const entries = rows.flatMap((row, i) => {
    if (row.every((value) => !value.trim())) return [];
    return [normalizeRecord(Object.fromEntries(columns.map((column, index) => [column, row[indexes[index]] ?? ""])), i + 2, strict, source)];
  });
  if (!entries.length) throw new Error("El archivo no contiene registros.");
  if (entries.length > 2000) throw new Error("El límite es de 2.000 registros por archivo.");
  return entries;
}

export function parseRecords(csv: string, strict = false, source?: FinancialSource) {
  return parseFinancialRows(csvRows(csv.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n")), strict, source);
}

const incomplete = (entry: RecordEntry, source: FinancialSource) => !!entry.issues?.length || !entry.id || (source === "SOURCE_B" && !entry.reference) || !entry.date || entry.cents === null || entry.cents <= 0;
const paymentKey = (entry: RecordEntry) => JSON.stringify([entry.reference, entry.invoice, entry.customer, entry.date, entry.cents, entry.currency]);
const rejected = (entry: RecordEntry) => entry.paymentStatus === "RECHAZADO" || entry.paymentStatus === "CANCELADO";

function compareAmounts(payment: RecordEntry, operation: RecordEntry, rates: Rates) {
  if (payment.cents === null || operation.cents === null) return null;
  if (payment.currency === operation.currency || !payment.currency || !operation.currency) return payment.cents - operation.cents;
  const a = rates[payment.currency], b = rates[operation.currency];
  return a && b ? Math.round(payment.cents * a) - Math.round(operation.cents * b) : null;
}

export function reconcile(payments: RecordEntry[], operations: RecordEntry[], rates: Rates = {}): Result[] {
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
  const valid = operations.filter((entry) => !incomplete(entry, "SOURCE_A") && !rejected(entry) && operationIds.get(entry.id) === 1);
  for (const payment of payments) {
    if (incomplete(payment, "SOURCE_B")) {
      record("Incompleta", "El pago tiene campos obligatorios vacíos o inválidos.", payment);
      continue;
    }
    if (rejected(payment)) {
      record("Rechazada", "La fuente reporta el pago como rechazado o cancelado.", payment);
      continue;
    }
    const candidates = valid.filter((operation) =>
      operation.reference === payment.reference || operation.id === payment.id ||
      (payment.invoice && payment.invoice === operation.invoice && payment.customer === operation.customer));
    if (seenIds.has(payment.id) || seenPayments.has(paymentKey(payment))) {
      record("Duplicada", "Ya se recibió un pago con el mismo ID o con la misma referencia, fecha e importe.", payment, candidates.length === 1 ? candidates[0] : undefined);
      continue;
    }
    seenIds.add(payment.id);
    seenPayments.add(paymentKey(payment));
    const exact = candidates.filter((item) => item.date === payment.date && compareAmounts(payment, item, rates) === 0 &&
      item.reference === payment.reference && item.invoice === payment.invoice && item.customer === payment.customer);
    const operation = exact.length === 1 ? exact[0] : candidates.length === 1 ? candidates[0] : undefined;
    candidates.forEach((item) => referenced.add(item.line));
    if (!candidates.length) {
      const possible = valid.filter((item) => item.date === payment.date && compareAmounts(payment, item, rates) === 0 && !used.has(item.line));
      if (possible.length === 1) referenced.add(possible[0].line);
      record(possible.length ? "Pendiente de revisión" : "Sin correspondencia",
        possible.length ? "Hay coincidencia por fecha e importe, pero la referencia es distinta." : "No se encontró una operación válida con la misma referencia, ni una candidata por fecha e importe.", payment, possible.length === 1 ? possible[0] : undefined);
    } else if (!operation || used.has(operation.line)) {
      record("Pendiente de revisión", "La referencia tiene varias candidatas o la operación ya está conciliada.", payment, operation);
    } else if (payment.paymentStatus === "PENDIENTE") {
      record("Pendiente de revisión", "El pago todavía no está confirmado en su fuente.", payment, operation);
    } else if (compareAmounts(payment, operation, rates) === null) {
      record("Pendiente de revisión", "Falta una tasa de prueba para comparar ambas monedas.", payment, operation);
    } else if (exact.length === 1) {
      used.add(operation.line);
      record("Conciliada", "Coinciden referencia, importe y fecha.", payment, operation);
    } else if ((compareAmounts(payment, operation, rates) ?? 0) < 0) {
      record("Pago parcial", "El importe recibido es menor que el importe de la factura.", payment, operation);
    } else if (compareAmounts(payment, operation, rates) !== 0 && operation.date !== payment.date) {
      record("Pendiente de revisión", "La referencia coincide, pero difieren el importe y la fecha.", payment, operation);
    } else if (compareAmounts(payment, operation, rates) !== 0) {
      record("Diferencia de importe", "La referencia y la fecha coinciden, pero el importe es distinto.", payment, operation);
    } else if (operation.date !== payment.date) {
      record("Diferencia de fecha", "La referencia y el importe coinciden, pero la fecha es distinta.", payment, operation);
    } else {
      record("Pendiente de revisión", "Coinciden importe y fecha, pero difieren otros datos del registro.", payment, operation);
    }
  }
  for (const operation of operations) {
    if (incomplete(operation, "SOURCE_A")) record("Incompleta", "La operación tiene campos obligatorios vacíos o inválidos.", undefined, operation);
    else if (rejected(operation)) record("Rechazada", "La fuente reporta la operación como rechazada o cancelada.", undefined, operation);
    else if (operationIds.get(operation.id)! > 1) record("Duplicada", "El ID de la operación se repite en el archivo.", undefined, operation);
    else if (!referenced.has(operation.line)) record("Sin correspondencia", "No se encontró un pago asociado a la operación.", undefined, operation);
  }
  return results;
}

export const demoPayments = `${financialColumns.join(",")}
P-101,F-101,2026-12-10,24850.00,MXN,C-01,R-101,PAGADO
P-102,F-102,10/12/2026,8420.50,MXN,C-02,R-102,PARCIAL
P-103,F-103,2026-12-09,46200.00,ARS,C-03,R-103,PROCESADO
P-104,F-101,2026-12-10,24850.00,MXN,C-01,R-101,PAGADO
P-105,F-999,2026-12-11,120.00,COP,C-04,R-105,PAGADO
P-106,F-106,2026-12-11,280.00,COP,C-04,,PAGADO
P-107,F-104,2026-12-10,12680.00,COP,C-04,R-OTRA,PAGADO
P-108,F-108,2026-12-11,550.00,MXN,C-01,R-108,RECHAZADO`;

export const demoOperations = `${financialColumns.join(",")}
O-101,F-101,2026-12-10,24850.00,MXN,C-01,R-101,PENDIENTE
O-102,F-102,2026-12-10,8500.00,MXN,C-02,R-102,PENDIENTE
O-103,F-103,2026-12-10,46200.00,ARS,C-03,R-103,PENDIENTE
O-104,F-104,2026-12-10,12680.00,COP,C-04,R-104,PENDIENTE
O-109,F-109,2026-12-11,900.00,COP,C-04,R-109,PENDIENTE`;
