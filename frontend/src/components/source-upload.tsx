"use client";

import { useState } from "react";
import { FileUp } from "lucide-react";
import { canSendUpload, sendUpload } from "@/services/upload-service";
import { readFinancialFile } from "./financial-files";
import type { FinancialSource, RecordEntry } from "./reconciliation";
import { T } from "./regional";

export const sourceLabels = {
  SOURCE_A: "Fuente A · Facturación y cuentas por cobrar",
  SOURCE_B: "Fuente B · Movimientos bancarios y pagos",
};

export type UploadEntry = {
  id: string;
  source: FinancialSource;
  filename: string;
  sheet?: string;
  date: string;
  reviewer: string;
  message: string;
  issues: string[];
  destination: "API" | "Local";
  ready: boolean;
};

export function SourceUpload({ source, authenticated, disabled, onBusy, onReset, onComplete }: {
  source: FinancialSource;
  authenticated: boolean;
  disabled: boolean;
  onBusy: (busy: boolean) => void;
  onReset: () => void;
  onComplete: (entry: Omit<UploadEntry, "reviewer">, records: RecordEntry[]) => void;
}) {
  const [file, setFile] = useState<File>();
  const [sheets, setSheets] = useState<string[]>([]);
  const [sheet, setSheet] = useState("");
  const [entry, setEntry] = useState<Omit<UploadEntry, "reviewer">>();
  const [busy, setBusy] = useState(false);
  const remote = file ? canSendUpload(file, authenticated) : false;

  async function submit() {
    if (!file || busy || disabled) return;
    setBusy(true);
    onBusy(true);
    const attempt: Omit<UploadEntry, "reviewer"> = {
      id: crypto.randomUUID(), source, filename: file.name, date: new Date().toISOString(),
      message: "", issues: [], destination: "Local", ready: false,
    };
    let records: RecordEntry[] = [];
    try {
      const parsed = await readFinancialFile(file, source, sheet || undefined);
      if (parsed.sheets) {
        setSheets(parsed.sheets);
        return;
      }
      records = parsed.records;
      attempt.sheet = parsed.sheetName;
      attempt.issues = records.flatMap((row) => row.issues?.length ? [`Fila ${row.line}: ${row.issues.join(", ")}`] : []);
      if (attempt.issues.length) {
        attempt.message = `Hay errores en ${attempt.issues.length} de ${records.length} registros. Corrige el archivo y vuelve a cargarlo.`;
      } else if (remote) {
        attempt.destination = "API";
        const result = await sendUpload(file, source, attempt.sheet);
        Object.assign(attempt, result);
      } else {
        attempt.ready = true;
        attempt.message = `${records.length} registros validados en este navegador.`;
      }
    } catch (error) {
      attempt.message = error instanceof Error ? error.message : "No se pudo cargar el archivo.";
    } finally {
      setBusy(false);
      onBusy(false);
    }
    setEntry(attempt);
    onComplete(attempt, records);
  }

  return <section className="recon-box recon-file">
    <label><FileUp aria-hidden="true" /><strong><T s={sourceLabels[source]} /></strong>
      <input type="file" accept=".csv,.xlsx" disabled={disabled} onChange={(event) => {
        setFile(event.target.files?.[0]);
        setSheets([]);
        setSheet("");
        setEntry(undefined);
        onReset();
      }} />
    </label>
    {!!sheets.length && <label>Hoja de Excel
      <select value={sheet} disabled={disabled || !!entry} onChange={(event) => setSheet(event.target.value)}>
        <option value="">Selecciona una hoja</option>
        {sheets.map((name) => <option key={name}>{name}</option>)}
      </select>
    </label>}
    <button className="secondary-btn" type="button" disabled={!file || disabled || Boolean(entry?.ready) || (sheets.length > 0 && !sheet)} onClick={() => void submit()}>
      {busy ? "Procesando…" : remote ? "Validar y enviar a la API" : "Validar y cargar"}
    </button>
    {file && !remote && <small>Carga local en este navegador.</small>}
    {entry && <div role={entry.ready ? "status" : "alert"}>
      <p>{entry.message}</p>
      <UploadIssues issues={entry.issues} />
    </div>}
  </section>;
}

export function UploadIssues({ issues }: { issues: string[] }) {
  return issues.length > 0 && <details>
    <summary><T s="Ver errores por fila" /></summary>
    <ul>{issues.map((issue, index) => <li key={index}>{issue}</li>)}</ul>
  </details>;
}
