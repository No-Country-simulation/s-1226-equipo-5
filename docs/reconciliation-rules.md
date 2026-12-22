# Especificación de reglas del motor de conciliación (RF-21 a RF-29)

**Estado:** propuesta técnica pendiente de validación de BE2 y PM/QA.  
**Alcance:** contrato funcional para comparar Fuente A (facturación/CxC) y Fuente B (banco/pagos). No implementa ejecución masiva, API ni persistencia.

## 1. Entradas y precondiciones (RF-21)

La ejecución recibe registros normalizados, su fuente, un identificador de ejecución y, cuando corresponda, el importe convertido a moneda base junto con la tasa y fecha de conversión. `financial_records` conserva actualmente valores originales como texto; por ello el motor debe consumir una proyección normalizada validada (RF-13 a RF-20), no inferir monedas ni convertir importes a partir de texto libre.

- Debe haber al menos un lote elegible de cada fuente. Un lote está elegible cuando la carga terminó correctamente, `ready_for_reconciliation` es verdadero y no hay errores de fila que bloqueen la conciliación.
- Excluir registros rechazados, anulados, cerrados o ya conciliados, salvo que la ejecución sea explícitamente una reevaluación autorizada. La política de reapertura debe quedar registrada.
- Normalizar identificadores y referencias con trim y comparación sin distinguir mayúsculas; no eliminar ceros iniciales ni puntuación interna. Nulos nunca coinciden entre sí.
- Parsear fechas como fecha local de negocio, montos con decimal exacto y monedas como código ISO. Un valor ilegible o una moneda sin conversión se marca como dato no evaluable y requiere revisión; no se interpreta como cero.
- Los conjuntos vacíos no son un error técnico: si una fuente no tiene registros, no se crean pares artificiales y la ejecución devuelve resumen `sin_registros elegibles` sin clasificación por fila. Fallos de BD, parser o servicio son errores técnicos y no deben convertirse en estados de negocio.

Flujo: validar lotes y registros → normalizar/identificar datos no evaluables → detectar duplicados en Fuente B → buscar candidatos A:B → aplicar precedencia (sección 3) → producir resultado por registro/candidato → guardar resultado y métricas en una única transacción lógica (RF-29). La ejecución debe ser idempotente para la misma versión de reglas y conjunto de entradas.

## 2. Atributos y reglas de comparación (RF-22, RF-23)

Campos canónicos: `transaction_id`, `invoice_number`, `operation_date`, `amount_original`, `currency_original`, `amount_base` (si se convirtió), `customer`, `bank_reference` y `payment_status`. Los nombres concretos de columnas de los CSV actuales varían, así que la adaptación de Fuente A/B pertenece al mapeo de BE2.

### Coincidencia exacta (RF-22)

Un par se considera exacto si satisface **todos** estos requisitos:

1. Hay una referencia de factura u operación identificable en ambos lados y coincide normalizada. Se acepta coincidencia por `invoice_number` de A con `bank_reference` de B; `transaction_id` solo se compara si representa el mismo identificador de negocio en ambas fuentes (no se asume que ID de pago e ID de operación sean equivalentes).
2. Ambos importes son válidos y la moneda coincide; o ambos tienen importe en moneda base calculado por la misma política de conversión. Diferencia absoluta ≤ 0.01 en moneda base (redondeo a 2 decimales).
3. Las fechas de operación/pago coinciden en el calendario de negocio.
4. El pago de B tiene estado confirmatorio (por ejemplo, liquidado/confirmado) y tipo de movimiento entrante. Estados de catálogo deben mapearse explícitamente; un estado desconocido no confirma el pago.

`customer` es señal de corroboración, no clave obligatoria, porque los nombres pueden variar entre sistemas. Un identificador presente en ambos y contradictorio impide auto-conciliar y fuerza revisión.

### Coincidencia parcial (RF-23)

Hay referencia coincidente (criterio 1 anterior), y el par falla exactamente un criterio tolerable: fecha con distancia de 1 a 3 días calendario, o diferencia de importe sobre 0.01 y hasta el mayor entre 1.00 unidad de moneda base y 0.5% del importe esperado. Debe conservarse cada atributo coincidente y la diferencia concreta. Dos o más diferencias, referencia ausente/ambigua o contradicción de identificadores llevan a revisión, no a coincidencia parcial automática. Estos umbrales son valores iniciales propuestos y requieren aprobación de BE2/PM/QA antes de codificar.

Conversión FX: comparar moneda original solo cuando es igual; monedas diferentes se comparan únicamente mediante importes base convertidos con la misma fecha/regla/tasa registrada. Falta de tasa equivale a no evaluable. No se compara una cantidad nominal entre monedas distintas.

## 3. Precedencia y clasificación (RF-24 a RF-28)

Aplicar en este orden, una vez validada la entrada. Un registro no puede quedar emparejado con más de un registro del otro lado en la misma ejecución, excepto cuando se clasifique explícitamente como pago parcial acumulable.

1. **Rechazado:** registro explícitamente rechazado/anulado o inválido por validación de negocio previa. Se excluye de emparejamiento. Datos insuficientes que puedan corregirse son `requiere revisión`, no rechazo.
2. **Duplicado (RF-25):** pagos B repetidos con misma referencia normalizada y monto/moneda/fecha equivalentes, o mismo ID de transacción. Si dos filas comparten referencia pero difieren en monto/fecha, no se declara duplicado automáticamente: revisión. El primer pago confirmado puede conciliarse; los siguientes duplicados se clasifican `discrepancia detectada` con `reason_code=duplicate_payment` y enlace al original. Un pago repetido aún no confirmado queda `pendiente de conciliación` hasta confirmar duplicidad.
3. **Exacto:** candidato único según sección 2 → `conciliado automáticamente`.
4. **Pago parcial (RF-26):** referencia única con pago confirmado menor que factura por más de tolerancia; diferencia positiva, moneda comparable y sin candidato conflictivo → `discrepancia detectada`, `reason_code=partial_payment`, registrando pagado, esperado y saldo. Si varios pagos B confirmados cubren una factura, sumar por referencia/factura y moneda dentro de la misma ejecución: si el total alcanza el importe esperado dentro de tolerancia, evaluar como conciliación exacta/parcial según fechas; si queda corto, parcial. No combinar monedas ni pagos no confirmados.
5. **Parcial / candidato no único:** un candidato supera reglas de coincidencia parcial → `posible coincidencia`; más de un candidato plausible, contradicción de identificadores, fecha/importe no evaluable o varias diferencias → `requiere revisión`.
6. **Pendiente (RF-27):** hay referencia/candidato relacionado pero el pago no está confirmado, o existe una factura cuyo vencimiento todavía no pasó y no hay pago → `pendiente de conciliación`. El vencimiento no forma parte de los campos actuales; hasta que BE2 lo proporcione, aplicar pendiente a facturas sin pago sin inferir vencimiento.
7. **Sin correspondencia (RF-24):** pago B confirmado sin candidato A → `discrepancia detectada` (`unmatched_payment`). Factura/operación A sin pago confirmado → `pendiente de conciliación` (`unmatched_invoice`) mientras no haya vencido; vencida sin pago → `discrepancia detectada` (`unpaid_overdue_invoice`). Sin campo de vencimiento, usar `pendiente de conciliación` y registrar `due_date_unavailable`.

### Significado de los seis estados

| Estado oficial | Regla de asignación | Puede auto cerrarse |
|---|---|---|
| `conciliado automáticamente` | Par único, confirmado, exacto y sin contradicciones | Sí |
| `posible coincidencia` | Un candidato único dentro de tolerancias parciales | No |
| `requiere revisión` | Ambigüedad, conflicto o atributo clave no evaluable | No |
| `discrepancia detectada` | Duplicado confirmado, parcial confirmado fuera de tolerancia, pago sin factura o factura vencida impaga | No |
| `pendiente de conciliación` | Relación no confirmada o factura sin pago aún no vencida / vencimiento desconocido | No |
| `rechazado` | Rechazado/anulado explícitamente o registro que incumple validación de negocio bloqueante | No |

## 4. Contrato de salida y persistencia (RF-29)

Persistir un objeto por resultado/registro evaluado con este contrato JSON. `source_a_record_id` o `source_b_record_id` pueden ser nulos para elementos sin correspondencia; `candidate_record_ids` conserva candidatos que no se autoemparejaron. UUIDs se serializan como texto, decimales como cadenas para evitar pérdida de precisión y fechas como ISO-8601.

```json
{
  "id": "UUID",
  "run_id": "UUID",
  "rules_version": "1.0.0",
  "source_a_record_id": "UUID|null",
  "source_b_record_id": "UUID|null",
  "candidate_record_ids": ["UUID"],
  "status": "conciliado automáticamente|posible coincidencia|requiere revisión|discrepancia detectada|pendiente de conciliación|rechazado",
  "reason_code": "exact_match|partial_match|partial_payment|duplicate_payment|unmatched_payment|unmatched_invoice|unpaid_overdue_invoice|unconfirmed_payment|invalid_record|ambiguous_candidate|uncomparable_currency",
  "summary": "Texto legible y estable para UI/auditoría",
  "matched_fields": ["invoice_number", "amount", "currency"],
  "differences": [{"field":"amount_base","expected":"100.00","actual":"99.00","delta":"-1.00","unit":"MXN"}],
  "amount_expected": "100.00|null",
  "amount_paid": "99.00|null",
  "currency": "MXN|null",
  "fx_rate": "17.123456|null",
  "fx_rate_date": "2026-10-25|null",
  "evaluated_at": "2026-10-25T15:00:00Z",
  "metadata": {"duplicate_of":"UUID|null","human_resolution":null}
}
```

`run_id` identifica lote de ejecución; almacenar también versión/configuración de reglas y origen de conversión FX para reproducibilidad. La tabla/repositorio de persistencia (fuera de esta tarea) debe indexar `run_id`, estado y ambos IDs de registro; conservar histórico y resolución humana sin sobrescribir el resultado calculado. Errores técnicos de una corrida se registran en el log de ejecución y no se guardan como estado de conciliación.

## 5. Integraciones y validación

- **BE2:** entregar campos canónicos, códigos de estado/tipo de movimiento, moneda y monto convertido con trazabilidad de tasa; acordar vencimiento de factura, mapeo de referencias e IDs.
- **BE1:** consumir `status`, `reason_code`, diferencias y registros involucrados como contexto de discrepancia; no decidir estado base.
- **FE / PM-QA:** usar exactamente los seis estados y los motivos/diferencias; casos de prueba para cada regla, precedencia, nulos, moneda, duplicados y ambigüedad.
- **Seguridad:** cuando se exponga por API, aplicar autenticación y permisos de Administrador financiero/Analista de operaciones existentes.

**Pendiente antes de considerar reglas consensuadas:** BE2 y PM/QA deben confirmar umbral de fecha (3 días), tolerancia monetaria (máx. 1.00 o 0.5%), fuente de vencimiento, estados que confirman liquidación, política FX, claves de identidad y tratamiento de pagos divididos. La especificación cubre RF-21 a RF-29, pero esta validación de equipo no puede declararse realizada por el cambio de código.
