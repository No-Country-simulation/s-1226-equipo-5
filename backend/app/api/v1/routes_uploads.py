from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.schemas.upload import SourceType, UploadResponse
from app.services.upload_validation_service import validate_and_persist_records
from app.services.xlsx_import_service import parse_xlsx_to_dataframe

router = APIRouter(prefix="/uploads", tags=["Uploads"])


def get_db():
    raise NotImplementedError("Conectar con la sesión de PostgreSQL del proyecto")


def get_current_active_user():
    return {"email": "pending_auth@local"}


@router.post(
    "/xlsx",
    response_model=UploadResponse,
    status_code=status.HTTP_200_OK,
    summary="Importar archivo Excel (.xlsx) de registros financieros (RF-06 a RF-12)",
    description=(
        "Carga un archivo .xlsx perteneciente a Fuente A (facturación/cuentas por cobrar) "
        "o Fuente B (movimientos bancarios/pagos), valida estructura y campos obligatorios, "
        "persiste los registros en PostgreSQL y registra la operación en el historial."
    ),
)
async def upload_xlsx_file(
    file: UploadFile = File(..., description="Archivo en formato Excel (.xlsx)"),
    source_type: SourceType = Form(..., description="Origen financiero: SOURCE_A o SOURCE_B"),
    sheet_name: str | None = Form(
        default=None,
        description="Nombre de la hoja (obligatorio si el libro tiene múltiples hojas)",
    ),
    current_user=Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> UploadResponse:
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Formato no soportado en este endpoint. Debe subir un archivo .xlsx.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El archivo .xlsx recibido está vacío.",
        )

    parse_result = parse_xlsx_to_dataframe(content=content, sheet_name=sheet_name)

    # Identificador legible del usuario autenticado para trazabilidad (RF-12)
    if isinstance(current_user, dict):
        user_identifier = str(current_user.get("email") or current_user.get("id") or "unknown")
    else:
        user_identifier = str(getattr(current_user, "email", None) or getattr(current_user, "id", "unknown"))

    return validate_and_persist_records(
        db=db,
        df=parse_result.df,
        filename=file.filename,
        sheet_name=parse_result.resolved_sheet,
        source_type=source_type,
        uploaded_by=user_identifier,
    )