from io import BytesIO
from zipfile import BadZipFile
import openpyxl
from openpyxl.utils.exceptions import InvalidFileException
import pandas as pd
from fastapi import HTTPException, status


class XlsxParseResult:
    def __init__(self, df: pd.DataFrame, resolved_sheet: str):
        self.df = df
        self.resolved_sheet = resolved_sheet


def parse_xlsx_to_dataframe(content: bytes, sheet_name: str | None = None) -> XlsxParseResult:
    """
    Lee un archivo .xlsx con openpyxl + pandas de manera controlada,
    evitando excepciones 500 por archivos dañados, hojas ambiguas o filas vacías.
    """
    try:
        wb = openpyxl.load_workbook(filename=BytesIO(content), read_only=True, data_only=True)
    except (BadZipFile, InvalidFileException, KeyError, ValueError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo .xlsx está corrupto o no tiene una estructura Excel válida.",
        ) from exc

    try:
        available_sheets = wb.sheetnames
        if not available_sheets:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El libro Excel no contiene hojas disponibles.",
            )

        if sheet_name:
            if sheet_name not in available_sheets:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"La hoja '{sheet_name}' no existe. Hojas disponibles: {available_sheets}",
                )
            target_sheet = sheet_name
        else:
            if len(available_sheets) > 1:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=(
                        f"El archivo contiene múltiples hojas ({available_sheets}). "
                        "Especifique el parámetro 'sheet_name' para evitar ambigüedad."
                    ),
                )
            target_sheet = available_sheets[0]
    finally:
        wb.close()

    try:
        # dtype=str evita que pandas altere ceros a la izquierda en facturas/referencias
        df = pd.read_excel(
            BytesIO(content),
            sheet_name=target_sheet,
            engine="openpyxl",
            dtype=str,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No se pudo procesar el contenido de la hoja '{target_sheet}': {str(exc)}",
        ) from exc

    # Limpieza de encabezados (evita fallos por espacios extra o columnas Unnamed)
    normalized_cols: list[str] = []
    for idx, col in enumerate(df.columns):
        col_str = str(col).strip().lower() if col is not None else ""
        if not col_str or col_str.startswith("unnamed:"):
            col_str = f"__unnamed_{idx}__"
        normalized_cols.append(col_str)

    if len(set(normalized_cols)) != len(normalized_cols):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El archivo contiene encabezados de columna duplicados.",
        )

    df.columns = normalized_cols

    # Conservar el número de fila real de Excel (fila 1 = encabezado, datos empiezan en fila 2)
    df["__excel_row_number__"] = range(2, len(df) + 2)

    # Eliminar filas completamente vacías (muy común al exportar desde Excel)
    data_cols = [c for c in df.columns if c != "__excel_row_number__"]
    if data_cols:
        cleaned = df[data_cols].apply(lambda col: col.map(lambda v: None if pd.isna(v) or str(v).strip() == "" else str(v).strip()))
        non_empty_mask = cleaned.notna().any(axis=1)
        df = pd.concat([cleaned[non_empty_mask], df.loc[non_empty_mask, ["__excel_row_number__"]]], axis=1)

    if df.empty:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"La hoja '{target_sheet}' no contiene registros financieros para importar.",
        )

    return XlsxParseResult(df=df, resolved_sheet=target_sheet)