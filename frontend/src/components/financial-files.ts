import { classification, parseFinancialRows, parseRecords, type Batch, type FinancialSource, type Result } from "./reconciliation";

/** Lee CSV o solicita la hoja de Excel antes de validar los registros de la fuente. */
export async function readFinancialFile(file: File, source: FinancialSource, sheetName?: string) {
  if (file.size > 2_000_000) throw new Error("El archivo excede el límite de 2 MB.");
  if (/\.csv$/i.test(file.name)) return { records: parseRecords(await file.text(), true, source) };
  if (!/\.xlsx$/i.test(file.name)) throw new Error("Selecciona un archivo CSV o Excel (.xlsx).");
  const { Workbook } = await import("exceljs");
  const workbook = new Workbook();
  await workbook.xlsx.load(await file.arrayBuffer());
  if (!sheetName && workbook.worksheets.length > 1) return { sheets: workbook.worksheets.map(({ name }) => name) };
  const sheet = sheetName ? workbook.getWorksheet(sheetName) : workbook.worksheets[0];
  if (!sheet) throw new Error("El archivo Excel no contiene hojas.");
  if (sheet.rowCount > 2001 || sheet.columnCount > 100) throw new Error("La primera hoja admite hasta 2.000 registros y 100 columnas.");
  const rows = Array.from({ length: sheet.rowCount }, (_, index) => {
    const row = sheet.getRow(index + 1);
    return Array.from({ length: sheet.columnCount }, (_, column) => {
      const cell = row.getCell(column + 1);
      return cell.value instanceof Date ? cell.value.toISOString().slice(0, 10) : cell.text;
    });
  });
  return { records: parseFinancialRows(rows, true, source), sheetName: sheet.name };
}

export function summarize(results: Result[]) {
  const payments = results.filter((item) => item.payment);
  const matched = payments.filter((item) => item.status === "Conciliada").length;
  const count = (status: Result["status"]) => results.filter((item) => item.status === status).length;
  return {
    processed: new Set(results.flatMap((item) => [
      ...(item.payment ? [`B:${item.payment.line}`] : []),
      ...(item.operation ? [`A:${item.operation.line}`] : []),
    ])).size,
    payments: payments.length,
    matched,
    percentage: payments.length ? matched / payments.length : 0,
    discrepancies: results.filter((item) => classification(item) === "Discrepancia detectada").length,
    pending: results.filter((item) => ["Posible coincidencia", "Requiere revisión", "Pendiente de conciliación"].includes(classification(item))).length,
    duplicates: count("Duplicada"),
    partials: count("Pago parcial"),
  };
}

function download(blob: Blob, filename: string) {
  const location = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = location;
  link.download = filename;
  link.click();
  window.setTimeout(() => URL.revokeObjectURL(location), 1000);
}

export async function exportReport(batch: Batch, results: Result[], format: "xlsx" | "pdf", translate: (value: string) => string) {
  const t = translate;
  const totals = summarize(results);
  const metrics: [string, string | number][] = [
    ["Transacciones procesadas", totals.processed], ["Pagos conciliados", totals.matched],
    ["Porcentaje conciliado", `${(totals.percentage * 100).toFixed(1)}%`],
    ["Discrepancias", totals.discrepancies], ["Pendientes", totals.pending],
    ["Duplicados", totals.duplicates], ["Pagos parciales", totals.partials],
  ];
  const headings = ["Pago", "Operación", "Factura", "Cliente", "Fecha", "Importe recibido", "Moneda del pago", "Importe esperado", "Moneda de la factura", "Clasificación", "Estado", "Motivo", "Revisiones"];
  const rows = results.map((item) => {
    const source = item.payment ?? item.operation;
    return [
      item.payment?.id ?? "", item.operation?.id ?? "", item.operation?.invoice || item.payment?.invoice || "", source?.customer ?? "",
      source?.date ?? "", item.payment?.cents == null ? "" : item.payment.cents / 100, item.payment?.currency ?? "",
      item.operation?.cents == null ? "" : item.operation.cents / 100, item.operation?.currency ?? "",
      t(classification(item)), t(item.status), t(item.reason),
      item.history.slice(1).map((entry) => `${entry.date} · ${t(entry.status)} · ${entry.note}`).join("\n"),
    ];
  });
  if (format === "xlsx") {
    const { Workbook } = await import("exceljs");
    const workbook = new Workbook();
    const summary = workbook.addWorksheet(t("Resumen"));
    summary.addRows([[t("Fuente A"), batch.operations], [t("Fuente B"), batch.payments], [t("Fecha"), batch.date], ...metrics.map(([label, value]) => [t(label), value])]);
    const sheet = workbook.addWorksheet(t("Resultados"));
    sheet.addRow(headings.map(t)).font = { bold: true };
    sheet.addRows(rows);
    sheet.columns.forEach((column) => { column.width = 24; });
    const output = await workbook.xlsx.writeBuffer();
    download(new Blob([new Uint8Array(output)], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" }), "ai-financial-reporte.xlsx");
    return;
  }
  const { jsPDF } = await import("jspdf");
  const document = new jsPDF();
  let y = 18;
  const line = (value: string) => {
    for (const text of document.splitTextToSize(value, 178) as string[]) {
      if (y > 280) { document.addPage(); y = 18; }
      document.text(text, 16, y);
      y += 6;
    }
  };
  document.setFontSize(15);
  line("AI Financial");
  document.setFontSize(10);
  line(`${batch.operations} / ${batch.payments} · ${batch.date}`);
  for (const [label, value] of metrics) line(`${t(label)}: ${value}`);
  rows.forEach((row, index) => {
    y += 3;
    line(`#${index + 1} · ${row.slice(0, 11).flatMap((value, column) => value === "" ? [] : [`${t(headings[column])}: ${value}`]).join(" / ")}`);
    line(String(row[11]));
    if (row[12]) line(String(row[12]));
  });
  document.save("ai-financial-reporte.pdf");
}
