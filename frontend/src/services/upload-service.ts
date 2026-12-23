import type { FinancialSource } from "@/components/reconciliation";
import { apiRequest, ApiError } from "./api-client";
import { clearSession, readSession } from "./auth-service";

const xlsxPath = process.env.NEXT_PUBLIC_XLSX_UPLOAD_PATH;

export function canSendUpload(file: File, authenticated: boolean) {
  return authenticated && Boolean(xlsxPath) && /\.xlsx$/i.test(file.name);
}

/** Envía un Excel validado con su fuente y adapta el resultado de FastAPI. */
export async function sendUpload(file: File, source: FinancialSource, sheet?: string) {
  const session = readSession();
  if (!session) throw new Error("La sesión terminó. Vuelve a iniciar sesión.");
  const body = new FormData();
  body.append("file", file);
  body.append("source_type", source);
  if (sheet) body.append("sheet_name", sheet);
  try {
    const response = await apiRequest(xlsxPath, {
      method: "POST", body, headers: { Authorization: `Bearer ${session.token}` },
      signal: AbortSignal.timeout(60_000),
    });
    const result = await response.json();
    if (typeof result.batch_id !== "string" || result.source_type !== source ||
      typeof result.message !== "string" || typeof result.ready_for_reconciliation !== "boolean" ||
      !Array.isArray(result.row_errors) || !["COMPLETED", "COMPLETED_WITH_ERRORS", "FAILED"].includes(result.status)) {
      throw new ApiError("response");
    }
    return {
      id: result.batch_id as string,
      message: result.message as string,
      ready: result.ready_for_reconciliation && result.status === "COMPLETED",
      issues: [
        ...(result.structure_error?.missing_columns ?? [] as string[]).map((field: string) => `Falta la columna ${field}`),
        ...result.row_errors.map((row: { row_number: number; missing_fields: string[] }) =>
          `Fila ${row.row_number}: ${row.missing_fields.join(", ")}`),
      ] as string[],
    };
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      clearSession();
      window.location.replace("/login");
    }
    if (error instanceof ApiError && [404, 405, 501].includes(error.status ?? 0)) {
      throw new Error("El endpoint de carga XLSX todavía no está disponible.");
    }
    if (error instanceof ApiError && error.status === 403) throw new Error("Tu cuenta no tiene permiso para enviar archivos.");
    throw new Error("No se pudo confirmar el envío a la API. Consulta el historial del servidor antes de reintentar.");
  }
}
