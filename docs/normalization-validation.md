# Normalización y validación de valores financieros (RF-14 a RF-16)

Esta capa se ejecuta al validar cada fila y antes de que los datos queden listos para conversión RF-20 o conciliación RF-21. No lee archivos ni modifica las columnas de entrada: conserva monto, moneda, fecha e identificadores tal como llegaron en las columnas del registro y bajo sus nombres originales en `raw_payload`.

Los valores de trabajo quedan en `financial_records.raw_payload._validation.normalized`; incidencias quedan en `financial_records.raw_payload._validation.issues` y también se exponen en `UploadResponse.row_errors[].issues`. Los códigos de error son estables para integración y QA.

## Fecha (RF-14)

- Salida canónica: `YYYY-MM-DD`.
- Acepta fechas ISO, timestamps ISO (usa la fecha escrita en el timestamp) y formatos separados `DD/MM/YYYY`, `DD-MM-YYYY`, `DD.MM.YYYY`. La función permite políticas DMY o MDY; el pipeline usa STRICT para no inferir silenciosamente una fecha regional.
- En modo STRICT, una fecha separada que admita ambas lecturas (por ejemplo `03/04/2026` o `03-04-2026`) retorna `DATE_AMBIGUOUS`. Fechas vacías y no parseables reportan `DATE_MISSING` y `DATE_INVALID`. Una política configurada inválidamente retorna `DATE_POLICY_INVALID`.
- Los identificadores se recortan, pasan a mayúsculas y colapsan espacios internos. Se preservan ceros iniciales, guiones, puntos y demás puntuación para no colapsar claves diferentes.

## Montos (RF-15)

- Se parsean con `Decimal`, nunca con aritmética binaria `float`. La salida normalizada es una cadena decimal sin separador de miles.
- Se aceptan decimal con punto o coma, espacios como separador de grupos, y formatos mixtos como `1,234.56` / `1.234,56`. Si hay un único separador seguido por tres dígitos se interpreta como separador de miles (`1,234` → `1234`); el contrato debe confirmarse con PM/BE2 porque ese texto también puede significar un decimal de tres posiciones.
- NaN, infinito, vacío y texto mal formado se reportan como `AMOUNT_INVALID` / `AMOUNT_MISSING`. El valor cero se reporta `AMOUNT_ZERO`; los negativos `AMOUNT_NEGATIVE`. Ambos están deshabilitados por defecto para A y B. Reembolsos, notas crédito o movimientos reversados requieren una política explícita antes de habilitarlos.

## Moneda (RF-16)

- Se recortan espacios y se convierte el código a mayúsculas.
- Catálogo soportado: `MXN`, `ARS`, `COP`. Faltante: `CURRENCY_MISSING`; fuera del catálogo: `CURRENCY_UNSUPPORTED`.
- No se acepta símbolo (`$`) como sustituto de código ISO porque es ambiguo.

## Carga y política de incidencias

Se conserva en PostgreSQL cada fila recibida, incluso si tiene errores de monto/moneda/fecha, con sus valores fuente y metadatos de validación. El lote queda con errores y `ready_for_reconciliation=false` si alguna fila tiene campos requeridos ausentes o una incidencia. Filas inválidas no se descartan silenciosamente. `valid_rows` cuenta filas sin incidencias; `error_rows` cuenta filas con una o más incidencias. El DataFrame vacío no arroja una excepción y no queda listo para conciliar.

El contrato de error es `{field, error_code, message, original_value}`. Errores de datos no se lanzan como excepción: el guardado conserva la trazabilidad y bloquea la etapa posterior. Fallos técnicos de persistencia siguen siendo errores del servicio y propagan el rollback existente.

## Decisiones que necesitan confirmación del equipo

1. Política DMY predeterminada y tratamiento de fechas ambiguas cuando el lote no identifica locale.
2. Interpretación de un separador único con tres decimales (`1,234`).
3. Si montos cero/negativos son válidos en alguna fuente o estado de pago.
4. Si cualquier incidencia debe bloquear todo el lote (comportamiento integrado actual) o si BE2/BE3 permitirán conciliación parcial de filas válidas.

No se agrega endpoint de preview. La validación se integra en el procesamiento existente, así no se abre una superficie API adicional ni se modifica autenticación.
