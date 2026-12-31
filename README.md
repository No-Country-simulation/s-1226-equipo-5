# BE 1 — Resúmenes y Priorización de Incidencias (Gemini)

> Rama: `BE-1-Implementar-resumenes-y-priorizacion-de-incidencias`
> Módulo: Backend — Análisis inteligente de conciliación (FastAPI + Google Gemini)
> Endpoints principales:
> - `GET /api/v1/ai/incidents`
> - `GET /api/v1/ai/reconciliation-summary`

---

## 1. Descripción general

Esta rama implementa el requisito **BE 1 — Implementar resúmenes y priorización de incidencias**: generar un **resumen ejecutivo del proceso de conciliación** y **priorizar las incidencias** según su impacto (monto en riesgo), urgencia (prioridad) y fecha, para facilitar la revisión del equipo de operaciones.

Características clave:

- **Listado priorizado de incidencias** ordenado por `prioridad (CRITICA > ALTA > MEDIA > BAJA) → monto en riesgo → fecha`.
- **Resumen ejecutivo global** con métricas agregadas (total de incidencias, desglose por prioridad, monto total en riesgo), top N de incidencias y texto de resumen.
- **Texto de resumen con IA (Gemini) y fallback determinístico**: si Gemini no está disponible o la cuota está agotada, el endpoint sigue respondiendo `200` con un resumen generado por reglas.
- **No altera** el resultado determinístico del motor de conciliación: solo lee `ai_analyses` y `reconciliation_results`.
- **Seguro**: requiere JWT válido (`get_current_user`).
- **Concurrente**: el endpoint que puede invocar a Gemini es `async` y reutiliza `asyncio.to_thread` vía `call_gemini`, sin bloquear el event loop.

---

## 2. Arquitectura del cambio

```
backend/
├── app/
│   ├── api/v1/
│   │   └── routes_ai.py          # + GET /incidents, GET /reconciliation-summary
│   ├── schemas/
│   │   └── ai_analysis.py        # + PriorityBreakdown, TopIncident,
│   │                             #   ExecutiveSummaryResponse, IncidentListResponse
│   └── services/
│       └── ai_service.py         # + _priority_weight, _to_top_incident,
│                                 #   list_prioritized_incidents,
│                                 #   _build_executive_summary_prompt,
│                                 #   build_executive_summary
```

### Flujo del listado priorizado (`GET /api/v1/ai/incidents`)

```
Cliente
  │  GET /api/v1/ai/incidents?page=1&page_size=20&priority=ALTA
  ▼
routes_ai.list_incidents
  │  1. Valida paginación (page>=1, 1<=page_size<=100)
  │  2. Llama ai_service.list_prioritized_incidents(...)
  ▼
ai_service.list_prioritized_incidents
  │  1. Query AIAnalysis outerjoin ReconciliationResult
  │  2. Filtro opcional por priority (normalizado a UPPER_SNAKE_CASE)
  │  3. Ordena por peso de prioridad DESC, amount_at_risk DESC, analyzed_at DESC
  │  4. Pagina en memoria y devuelve items/total/page/page_size/total_pages
  ▼
Respuesta 200 IncidentListResponse
```

### Flujo del resumen ejecutivo (`GET /api/v1/ai/reconciliation-summary`)

```
Cliente
  │  GET /api/v1/ai/reconciliation-summary?top_n=5
  ▼
routes_ai.get_reconciliation_summary (async)
  │  1. Valida top_n (1..50)
  │  2. await ai_service.build_executive_summary(...)
  ▼
ai_service.build_executive_summary
  │  1. Query AIAnalysis outerjoin ReconciliationResult
  │  2. Calcula total_incidents, by_priority, total_amount_at_risk
  │  3. Ordena y toma top_n incidencias
  │  4. Si AI_ANALYSIS_ENABLED y hay incidencias:
  │       await call_gemini(prompt de resumen ejecutivo)
  │     Si falla o cuota agotada → fallback determinístico
  ▼
Respuesta 200 ExecutiveSummaryResponse
```

---

## 3. Endpoints

### 3.1 `GET /api/v1/ai/incidents`

Listado paginado de incidencias priorizadas.

- **Autenticación:** `Authorization: Bearer <JWT>`
- **Status:** `200 OK`

#### Query params

| Parámetro | Tipo | Default | Restricciones | Descripción |
|---|---|---|---|---|
| `page` | `int` | `1` | `>= 1` | Página actual (1-indexed). |
| `page_size` | `int` | `20` | `1..100` | Elementos por página. |
| `priority` | `str` | `null` | `ALTA` \| `MEDIA` \| `BAJA` \| `CRITICA` | Filtro opcional por prioridad. |

#### Response body (`IncidentListResponse`)

```json
{
  "items": [
    {
      "analysis_id": 42,
      "reconciliation_result_id": 15,
      "priority": "ALTA",
      "amount_at_risk": 1500.0,
      "currency": "MXN",
      "summary": "Pago parcial detectado. Diferencia de $1,500 MXN por revisar.",
      "analyzed_at": "2026-12-31T18:30:37Z"
    }
  ],
  "total": 13,
  "page": 1,
  "page_size": 20,
  "total_pages": 1
}
```

| Campo | Tipo | Descripción |
|---|---|---|
| `items` | `List[TopIncident]` | Incidencias ordenadas en la página actual. |
| `total` | `int` | Total de incidencias que coinciden con el filtro. |
| `page` | `int` | Página actual. |
| `page_size` | `int` | Elementos por página. |
| `total_pages` | `int` | Total de páginas. |

#### `TopIncident`

| Campo | Tipo | Descripción |
|---|---|---|
| `analysis_id` | `int \| null` | ID del análisis de IA asociado. |
| `reconciliation_result_id` | `int` | ID del resultado de conciliación. |
| `priority` | `str \| null` | Prioridad normalizada (`ALTA`/`MEDIA`/`BAJA`/`CRITICA`). |
| `amount_at_risk` | `float` | Monto en riesgo (valor absoluto de la diferencia). |
| `currency` | `str \| null` | Moneda de la incidencia. |
| `summary` | `str \| null` | Resumen del caso generado por IA. |
| `analyzed_at` | `datetime \| null` | Fecha UTC del análisis. |

#### Ordenamiento

Las incidencias se ordenan por:

1. **Peso de prioridad** descendente: `CRITICA (4) > ALTA (3) > MEDIA (2) > BAJA (1)`.
2. **Monto en riesgo** (`amount_at_risk`) descendente.
3. **Fecha de análisis** (`analyzed_at`) descendente (más recientes primero).

---

### 3.2 `GET /api/v1/ai/reconciliation-summary`

Resumen ejecutivo del proceso de conciliación.

- **Autenticación:** `Authorization: Bearer <JWT>`
- **Status:** `200 OK`

#### Query params

| Parámetro | Tipo | Default | Restricciones | Descripción |
|---|---|---|---|---|
| `top_n` | `int` | `5` | `1..50` | Cantidad de incidencias destacadas en el top. |

#### Response body (`ExecutiveSummaryResponse`)

```json
{
  "total_incidents": 13,
  "by_priority": {
    "alta": 3,
    "media": 7,
    "baja": 2,
    "critica": 1
  },
  "total_amount_at_risk": 18500.5,
  "top_incidents": [
    {
      "analysis_id": 42,
      "reconciliation_result_id": 15,
      "priority": "ALTA",
      "amount_at_risk": 1500.0,
      "currency": "MXN",
      "summary": "Pago parcial detectado. Diferencia de $1,500 MXN por revisar.",
      "analyzed_at": "2026-12-31T18:30:37Z"
    }
  ],
  "executive_summary": "Se analizaron 13 incidencias de conciliación con un monto total en riesgo de 18500.5. La prioridad dominante es MEDIA. Se recomienda revisar primero las 5 incidencias del top priorizado.",
  "model_used": "gemini-3.8-flash",
  "generated_at": "2026-12-31T18:35:10.123456"
}
```

| Campo | Tipo | Descripción |
|---|---|---|
| `total_incidents` | `int` | Total de incidencias analizadas. |
| `by_priority` | `PriorityBreakdown` | Conteo por prioridad (`alta`, `media`, `baja`, `critica`). |
| `total_amount_at_risk` | `float` | Suma de diferencias absolutas. |
| `top_incidents` | `List[TopIncident]` | Top N incidencias priorizadas. |
| `executive_summary` | `str` | Texto de resumen ejecutivo (IA o fallback determinístico). |
| `model_used` | `str \| null` | Modelo usado para el texto (si Gemini respondió). |
| `generated_at` | `datetime` | Marca UTC de generación. |

#### Comportamiento ante fallos de Gemini

- Si `AI_ANALYSIS_ENABLED=false` o Gemini falla (cuota `429`, timeout, error de red), el endpoint **no falla**: devuelve `200` con un `executive_summary` determinístico y `model_used: null`.
- Si no hay incidencias (`total_incidents = 0`), devuelve un resumen indicando que no hay incidencias analizadas.

---

## 4. Manejo de errores

| Código | Endpoint | Cuándo ocurre |
|---|---|---|
| `200` | `/incidents` | Listado devuelto (incluso si `items` está vacío). |
| `200` | `/reconciliation-summary` | Resumen generado (con IA o fallback). |
| `400` | `/incidents` | `page < 1`, `page_size < 1` o `page_size > 100`. |
| `400` | `/reconciliation-summary` | `top_n < 1` o `top_n > 50`. |
| `401` | Ambos | Sin JWT / token inválido o revocado. |
| `503` | Ambos | Error interno al consultar BD o generar el resumen. |

---

## 5. Pruebas rápidas (Swagger)

1. Abrir `https://s-1226-equipo-5.onrender.com/docs`.
2. Autorizar con JWT (`POST /api/v1/auth/login`).
3. **Listado priorizado:**
   ```
   GET /api/v1/ai/incidents?page=1&page_size=10
   ```
   → `200 OK` con `items` ordenados, `total`, `page`, `page_size`, `total_pages`.
4. **Filtro por prioridad:**
   ```
   GET /api/v1/ai/incidents?priority=ALTA
   ```
   → solo incidencias `ALTA`.
5. **Resumen ejecutivo:**
   ```
   GET /api/v1/ai/reconciliation-summary?top_n=5
   ```
   → `200 OK` con `total_incidents`, `by_priority`, `total_amount_at_risk`, `top_incidents`, `executive_summary`, `model_used`, `generated_at`.
6. **Paginación inválida (400):**
   ```
   GET /api/v1/ai/incidents?page=0
   ```
   → `400 Bad Request`.
7. **top_n inválido (400):**
   ```
   GET /api/v1/ai/reconciliation-summary?top_n=100
   ```
   → `400 Bad Request`.

---

## 6. Configuración relevante

| Variable | Default | Descripción |
|---|---|---|
| `GEMINI_API_KEY` | `""` | API key de Google AI. Obligatoria para el texto de resumen con IA. |
| `GEMINI_MODEL_NAME` | `gemini-3.8-flash` | Modelo utilizado. |
| `GEMINI_TIMEOUT_SECONDS` | `30` (Render: `120`) | Timeout por llamada a Gemini. |
| `AI_ANALYSIS_ENABLED` | `True` | Feature flag global del módulo de IA. Si es `false`, el resumen usa fallback determinístico. |

---

## 7. Decisiones de diseño

- **Ordenamiento en memoria:** se traen las filas del join `AIAnalysis × ReconciliationResult` y se ordenan en Python por peso de prioridad + monto + fecha. El volumen esperado es manejable; si crece, se puede migrar a `ORDER BY` en SQL.
- **Monto en riesgo:** se calcula como `abs(float(reconciliation_result.difference))`; si no hay resultado asociado o el valor no es convertible, se usa `0.0`.
- **Fallback determinístico:** el resumen ejecutivo nunca depende exclusivamente de Gemini. Si la IA falla o está deshabilitada, se genera un texto con las métricas agregadas (total, monto, prioridad dominante, top).
- **Normalización de prioridad:** el filtro `priority` se normaliza con `_normalize_enum_value` a `UPPER_SNAKE_CASE`, consistente con el enum PostgreSQL `prioritylevel`.
- **No persistencia del resumen:** el resumen ejecutivo se genera bajo demanda; no se guarda en BD. Si se requiere auditoría, se puede añadir una tabla o caché posterior.
- **Concurrencia:** `list_incidents` es síncrono (solo BD); `get_reconciliation_summary` es `async` porque puede invocar a Gemini vía `call_gemini` (`asyncio.to_thread`).

---

## 8. Commits relacionados

| Commit | Descripción |
|---|---|
| `<hash>` | `feat(be1): resumen ejecutivo del proceso y listado de incidencias priorizadas` |

> Reemplaza `<hash>` por el hash real del commit una vez subido.

---

## 9. Checklist de verificación

- [x] Esquemas `PriorityBreakdown`, `TopIncident`, `ExecutiveSummaryResponse`, `IncidentListResponse`.
- [x] Servicio `list_prioritized_incidents`, `build_executive_summary`, `_priority_weight`, `_to_top_incident`, `_build_executive_summary_prompt`.
- [x] Endpoints `GET /api/v1/ai/incidents` y `GET /api/v1/ai/reconciliation-summary`.
- [x] Autenticación JWT en ambos endpoints.
- [x] Validación de paginación y `top_n` (400).
- [x] Fallback determinístico si Gemini falla o está deshabilitado.
- [x] No altera el resultado determinístico del motor de conciliación.
- [ ] Prueba en Render con datos reales (capturas de `200` en `/incidents` y `/reconciliation-summary`).
- [ ] Captura del `400` por paginación inválida.

---

## 10. Referencias

- Swagger: `https://s-1226-equipo-5.onrender.com/docs`
- Health check: `https://s-1226-equipo-5.onrender.com/health`
- Reglas de conciliación: `docs/reconciliation-rules.md`
