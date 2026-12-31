# BE 1 — Identificación de Patrones Recurrentes con IA (Gemini)

> Rama: `BE-1-Implementar-identificacion-de-patrones`
> Módulo: Backend — Análisis inteligente de conciliación (FastAPI + Google Gemini)
> Endpoint principal: `POST /api/v1/ai/analyze-patterns`

---

## 1. Descripción general

Esta rama implementa el requisito **BE 1 — Identificación de patrones**: analizar **lotes** de resultados de conciliación financiera con Google Gemini para detectar **patrones recurrentes** entre casos (clientes con retrasos frecuentes, diferencias constantes por comisiones, errores repetitivos en referencias, etc.) y devolver hallazgos agrupados con recomendaciones accionables para el analista.

Características clave:

- Análisis **batch** en una sola llamada a Gemini (optimiza tokens).
- **No altera** el resultado determinístico del motor de conciliación: solo lee los resultados y devuelve hallazgos agregados.
- **Asíncrono y no bloqueante**: la llamada síncrona a Gemini se ejecuta en un hilo de trabajo con `asyncio.to_thread`, liberando el event loop de FastAPI.
- **Resiliente**: timeout configurable, parseo robusto de JSON, normalización de enums y valores por defecto.
- **Seguro**: requiere JWT válido; pre-valida existencia de IDs antes de gastar tokens.

---

## 2. Arquitectura del cambio

```
backend/
├── app/
│   ├── api/v1/
│   │   └── routes_ai.py          # + Endpoint POST /api/v1/ai/analyze-patterns
│   ├── schemas/
│   │   └── ai_analysis.py        # + PatternAnalysisRequest / PatternFinding / PatternAnalysisResponse
│   └── services/
│       └── ai_service.py         # + build_pattern_prompt / _normalize_pattern_finding / analyze_patterns
```

### Flujo de una petición

```
Cliente (Swagger/Frontend)
   │  POST /api/v1/ai/analyze-patterns  { "reconciliation_result_ids": [1,2,3] }
   ▼
routes_ai.analyze_patterns_endpoint
   │  1. Verifica feature flag AI_ANALYSIS_ENABLED (503 si deshabilitado)
   │  2. Valida lote no vacío (400)
   │  3. Pre-valida que al menos un ID exista en reconciliation_results (404 si ninguno)
   ▼
ai_service.analyze_patterns (async)
   │  1. Consulta ReconciliationResult por IDs
   │  2. Serializa el lote a dicts planos
   │  3. build_pattern_prompt(cases)
   │  4. await call_gemini(prompt)  → asyncio.to_thread(model.generate_content, ...)
   │  5. _normalize_pattern_finding(...) para cada hallazgo
   ▼
Respuesta 201 PatternAnalysisResponse
```

---

## 3. Endpoint

### `POST /api/v1/ai/analyze-patterns`

Analiza un lote de resultados de conciliación y devuelve patrones recurrentes.

- **Autenticación:** `Authorization: Bearer <JWT>` (cualquier usuario autenticado y activo).
- **Content-Type:** `application/json`
- **Status:** `201 Created`

#### Request body (`PatternAnalysisRequest`)

```json
{
  "reconciliation_result_ids": [1, 2, 3, 4, 5]
}
```

| Campo | Tipo | Restricciones | Descripción |
|---|---|---|---|
| `reconciliation_result_ids` | `List[int]` | `min_length=1`, `max_length=100` | IDs de resultados de conciliación a analizar como lote. |

#### Response body (`PatternAnalysisResponse`)

```json
{
  "total_cases_analyzed": 5,
  "patterns": [
    {
      "pattern_type": "FREQUENT_DELAY",
      "description": "Tres facturas del cliente ACME presentan pagos recibidos entre 5 y 8 días después de la fecha de vencimiento.",
      "affected_references": ["FACT-0001", "FACT-0002", "FACT-0003"],
      "frequency": 3,
      "severity": "ALTA",
      "recommendation": "Revisar términos de crédito con el cliente ACME y considerar cobro de intereses moratorios."
    }
  ],
  "summary": "Se detectaron 1 patrón recurrente en 5 casos analizados.",
  "model_used": "gemini-3.8-flash",
  "tokens_used": 1240,
  "analyzed_at": "2026-12-31T18:30:37.174542"
}
```

| Campo | Tipo | Descripción |
|---|---|---|
| `total_cases_analyzed` | `int` | Cantidad de resultados incluidos en el lote. |
| `patterns` | `List[PatternFinding]` | Hallazgos agrupados (puede ser `[]` si no hay evidencia suficiente). |
| `summary` | `str` | Resumen ejecutivo del análisis de lote. |
| `model_used` | `str` | Modelo de Gemini utilizado. |
| `tokens_used` | `int` | Tokens consumidos (control de costos). |
| `analyzed_at` | `datetime` | Marca de tiempo UTC del análisis. |

#### `PatternFinding`

| Campo | Tipo | Descripción |
|---|---|---|
| `pattern_type` | `str` | Categoría del patrón (`FREQUENT_DELAY`, `CONSTANT_COMMISSION`, `REPEATED_REFERENCE_ERROR`, `RECURRING_PARTIAL_PAYMENT`, `CURRENCY_PATTERN`, `DUPLICATE_PATTERN`, `OTHER`). |
| `description` | `str` | Explicación legible del patrón. |
| `affected_references` | `List[str]` | Referencias afectadas (facturas, pagos, clientes). |
| `frequency` | `int` | Casos del lote que presentan el patrón (>= 1). |
| `severity` | `str` | `ALTA` \| `MEDIA` \| `BAJA`. |
| `recommendation` | `str` | Acción correctiva sugerida para el analista. |

---

## 4. Manejo de errores

| Código | Cuándo ocurre | Detalle |
|---|---|---|
| `201` | Análisis de patrones exitoso | Respuesta `PatternAnalysisResponse`. |
| `400` | Lote vacío | `Debe proporcionar al menos un reconciliation_result_id.` |
| `401` | Sin JWT / token inválido o revocado | Respuesta estándar de `get_current_user`. |
| `403` | Usuario sin permisos | Respuesta estándar de RBAC. |
| `404` | Ningún ID del lote existe en BD | `Ninguno de los reconciliation_result_id proporcionados existe...` |
| `503` | Feature flag deshabilitado, error/timeout de Gemini o cuota agotada (`429`) | `Error al analizar patrones con IA: ...` |

> **Nota sobre cuota:** el free tier de Gemini tiene un límite diario (20 RPD para modelos Flash). Si se agota, Gemini devuelve `429` y el endpoint lo traduce a `503` con el detalle de cuota. El caso `404` **no** invoca a Gemini y no consume cuota.

---

## 5. Pruebas rápidas (Swagger)

1. Abrir `https://s-1226-equipo-5.onrender.com/docs`.
2. Autorizar con JWT (botón **Authorize** → `Bearer <token>`).
3. Ejecutar `POST /api/v1/ai/analyze-patterns`:

**Caso exitoso (lote con datos poblados):**
```json
{ "reconciliation_result_ids": [1, 2, 3, 4, 5] }
```
→ `201 Created` con `patterns`, `summary`, `model_used`, `tokens_used`, `analyzed_at`.

**Caso lote insuficiente / datos vacíos:**
```json
{ "reconciliation_result_ids": [1] }
```
→ `201 Created` con `patterns: []` y un `summary` explicando que no hay evidencia suficiente.

**Caso IDs inexistentes (no consume cuota):**
```json
{ "reconciliation_result_ids": [999999] }
```
→ `404 Not Found` inmediato, sin invocar a Gemini.

**Concurrencia:** mientras se ejecuta el caso exitoso, abrir en otra pestaña `https://s-1226-equipo-5.onrender.com/health` → debe responder `{"status":"ok","database":"connected"}` de inmediato (gracias a `asyncio.to_thread`).

---

## 6. Configuración relevante

Variables de entorno / `Settings` (`backend/app/core/config.py`):

| Variable | Default | Descripción |
|---|---|---|
| `GEMINI_API_KEY` | `""` | API key de Google AI. Obligatoria para invocar Gemini. |
| `GEMINI_MODEL_NAME` | `gemini-3.8-flash` | Modelo utilizado. |
| `GEMINI_TIMEOUT_SECONDS` | `30` (en Render: `120`) | Timeout por llamada a Gemini. |
| `AI_ANALYSIS_ENABLED` | `True` | Feature flag global del módulo de IA. |

Parámetros internos de `call_gemini`:

- `max_retries=1` (evita duplicar latencia y consumo de tokens).
- `response_mime_type="application/json"`.
- `temperature=0.2`, `max_output_tokens=1024`.
- Ejecución con `asyncio.to_thread(model.generate_content, ...)`.

---

## 7. Decisiones de diseño

- **Un solo llamado por lote:** se envía todo el lote en un único prompt para detectar recurrencia y ahorrar tokens frente a N llamadas individuales.
- **No persistencia del análisis de patrones:** a diferencia de `analyze_reconciliation` (que guarda en `ai_analyses`), este endpoint devuelve el resultado agregado sin crear filas. Si en el futuro se requiere auditoría de patrones, se puede añadir una tabla `ai_pattern_analyses` o un campo `analysis_type="PATTERN"` en `ai_analyses`.
- **Normalización de enums:** `pattern_type` y `severity` pasan por `_normalize_enum_value` para mantener consistencia con los catálogos del proyecto (`PATTERN_TYPES`, `PRIORITY_LEVELS`).
- **Pre-validación de IDs:** se consulta `ReconciliationResult.id.in_(ids)` antes de invocar Gemini; si ninguno existe, se devuelve `404` sin gastar cuota.
- **Concurrencia:** `analyze_patterns` es `async` y reutiliza `call_gemini`, que ejecuta la llamada bloqueante en un hilo de trabajo.

---

## 8. Commits relacionados

| Commit | Rama | Descripción |
|---|---|---|
| `6888f4b` | `BE-1-Implementar-identificacion-de-patrones` | `feat(be1): endpoint y servicio de identificación de patrones recurrentes en lote con Gemini` |
| `458f04a` | `BE-1-Configurar-integracion-con-Gemini` | Cherry-pick del commit anterior para desplegar en la rama de integración. |

---

## 9. Checklist de verificación

- [x] Esquemas Pydantic (`PatternAnalysisRequest`, `PatternFinding`, `PatternAnalysisResponse`).
- [x] Servicio `analyze_patterns`, `build_pattern_prompt`, `_normalize_pattern_finding`.
- [x] Endpoint `POST /api/v1/ai/analyze-patterns` con auth JWT.
- [x] Pre-validación de IDs (404) y feature flag (503).
- [x] Ejecución asíncrona no bloqueante (`asyncio.to_thread`).
- [x] Timeout configurable y `max_retries=1`.
- [x] Deploy en Render **Live** y verificación `201` en Swagger.
- [ ] Prueba con lote de varios IDs con datos poblados (pendiente de cuota / datos de ejemplo).
- [ ] Captura del `404` con IDs inexistentes adjunta al PR.

---

## 10. Referencias

- Documentación Swagger: `https://s-1226-equipo-5.onrender.com/docs`
- Health check: `https://s-1226-equipo-5.onrender.com/health`
- Reglas de conciliación: `docs/reconciliation-rules.md`
