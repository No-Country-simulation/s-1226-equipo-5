# =============================================================================
# backend/app/models/financial.py
# Modelos de dominio: Entidades financieras del sistema AI Financial Agent
# Implementa el patrón de mapeo objeto-relacional para gestión de transacciones,
# conciliación bancaria y manejo multicurrency
# =============================================================================

# Módulo estándar para definición de enumeraciones tipadas
import enum

# Módulo estándar para manejo de fechas y horas
from datetime import datetime

# Componentes del ORM de SQLAlchemy para definición de columnas y tipos de datos
# Numeric: precisión decimal para valores monetarios (evita errores de punto flotante)
# ForeignKey: integridad referencial entre tablas
# Text: campos de texto largo para datos sin estructura fija
from sqlalchemy import (
    Column, Integer, String, Enum, DateTime, Numeric,
    ForeignKey, Text, Date
)

# Decorador para establecer relaciones bidireccionales entre modelos
from sqlalchemy.orm import relationship

# Clase base declarativa que centraliza la configuración del metadata y engine
from app.core.database import Base


# =============================================================================
# ENUMERACIONES DEL DOMINIO
# Definición de catálogos de valores permitidos para garantizar integridad
# de datos y facilitar el mantenimiento del código
# =============================================================================

class FinancialSource(str, enum.Enum):
    """
    Identifica la fuente de origen de los datos financieros.
    
    Permite rastrear de qué sistema o banco proviene cada transacción,
    facilitando la conciliación y auditoría de datos.
    """
    FUENTE_A = "fuente_a"  # Ej: Banco principal, sistema ERP
    FUENTE_B = "fuente_b"  # Ej: Banco secundario, plataforma externa


class Currency(str, enum.Enum):
    """
    Catálogo de monedas soportadas por el sistema.
    
    Implementa manejo multicurrency para operaciones internacionales.
    Hereda de str para serialización directa a JSON.
    """
    MXN = "MXN"  # Peso mexicano
    ARS = "ARS"  # Peso argentino
    COP = "COP"  # Peso colombiano


class PaymentStatus(str, enum.Enum):
    """
    Estados del ciclo de vida de un pago/transacción.
    
    Flujo típico: PENDIENTE → CONCILIADO/PARCIAL/VENCIDO
    NO_IDENTIFICADO: transacción que no pudo ser matcheada
    """
    PENDIENTE = "pendiente"                    # Esperando conciliación
    CONCILIADO = "conciliado"                  # Match completo encontrado
    PARCIAL = "parcial"                        # Match parcial (monto diferente)
    VENCIDO = "vencido"                        # Fuera del tiempo esperado
    NO_IDENTIFICADO = "no_identificado"        # No se pudo identificar


class UploadStatus(str, enum.Enum):
    """
    Estados del proceso de carga y procesamiento de archivos.
    
    Permite monitorear el progreso y diagnosticar errores en la ingestión
    de datos desde archivos CSV/Excel.
    """
    PROCESANDO = "procesando"    # Archivo en proceso de parsing
    EXITOSO = "exitoso"          # Procesamiento completado sin errores
    FALLIDO = "fallido"          # Error crítico en el procesamiento
    PARCIAL = "parcial"          # Procesado con errores en algunas filas


# =============================================================================
# MODELO: FileUpload
# Gestiona la carga de archivos financieros (extractos bancarios, reportes)
# =============================================================================
class FileUpload(Base):
    """
    Representa un archivo financiero cargado al sistema.
    
    Responsabilidades:
    - Almacenar metadatos del archivo (nombre, referencia única)
    - Rastrear el progreso de procesamiento (filas totales/procesadas/errores)
    - Mantener trazabilidad del usuario que realizó la carga
    - Servir como punto de agregación para registros financieros hijos
    
    Patrón: Aggregate Root en Domain-Driven Design
    """
    __tablename__ = "file_uploads"

    # -------------------------------------------------------------------------
    # Identificadores y metadatos del archivo
    # -------------------------------------------------------------------------
    
    # Identificador único autoincremental - Clave primaria
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    
    # Nombre original del archivo cargado por el usuario
    # Útil para UI y trazabilidad, pero NO debe usarse como identificador único
    file_name = Column(String(255), nullable=False)
    
    # Referencia única generada por el sistema (UUID o hash)
    # Garantiza unicidad incluso si el usuario carga archivos con el mismo nombre
    # Indexado para búsquedas rápidas de validación de duplicados
    file_reference = Column(String(100), unique=True, nullable=False)
    
    # Fuente financiera de origen del archivo
    # Determina el formato de parsing y reglas de validación a aplicar
    financial_source = Column(Enum(FinancialSource), nullable=False)

    # -------------------------------------------------------------------------
    # Trazabilidad y auditoría
    # -------------------------------------------------------------------------
    
    # FK al usuario que realizó la carga - Integridad referencial
    # nullable=False: todo archivo debe tener un responsable
    uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    # Timestamp de carga - Inmutable, registro de cuándo se subió el archivo
    uploaded_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # -------------------------------------------------------------------------
    # Estado y métricas de procesamiento
    # -------------------------------------------------------------------------
    
    # Estado actual del proceso de ingestión
    # Default: PROCESANDO (inicia así, cambia según resultado)
    status = Column(Enum(UploadStatus), default=UploadStatus.PROCESANDO)
    
    # Contadores de filas para monitoreo de progreso
    # Permiten calcular porcentaje de avance: (processed_rows / total_rows) * 100
    total_rows = Column(Integer, default=0)          # Total de filas en el archivo
    processed_rows = Column(Integer, default=0)      # Filas procesadas exitosamente
    error_rows = Column(Integer, default=0)          # Filas con errores de validación
    
    # Mensaje de error descriptivo en caso de fallo
    # Nullable: solo se populate cuando status = FALLIDO
    error_message = Column(Text, nullable=True)

    # -------------------------------------------------------------------------
    # Relaciones ORM
    # -------------------------------------------------------------------------
    
    # Relación muchos-a-uno con User (quién subió el archivo)
    # back_populates: navegación bidireccional user.uploads
    user = relationship("User", back_populates="uploads")
    
    # Relación uno-a-muchos con FinancialRecord (registros extraídos del archivo)
    # Cascade delete: si se elimina el upload, se eliminan sus registros hijos
    financial_records = relationship(
        "FinancialRecord", 
        back_populates="upload",
        cascade="all, delete-orphan"  # ⚠️ Considerar si se desea este comportamiento
    )


# =============================================================================
# MODELO: FinancialRecord
# Representa una transacción financiera individual extraída de un archivo
# =============================================================================
class FinancialRecord(Base):
    """
    Representa una transacción financiera atómica.
    
    Responsabilidades:
    - Almacenar datos crudos de la transacción (monto, fecha, descripción)
    - Soportar conversión de moneda (monto original vs convertido)
    - Facilitar procesos de conciliación bancaria
    - Mantener datos raw para auditoría y re-procesamiento
    
    Patrón: Entity con valor monetario y metadata de conciliación
    """
    __tablename__ = "financial_records"

    # -------------------------------------------------------------------------
    # Identificadores y referencias
    # -------------------------------------------------------------------------
    
    # Identificador único autoincremental - Clave primaria
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    
    # FK al archivo de origen - Traza de procedencia
    # Indexado para queries frecuentes: "obtener todos los registros de este upload"
    upload_id = Column(
        Integer, 
        ForeignKey("file_uploads.id"), 
        nullable=False, 
        index=True
    )
    
    # Fuente financiera - Redundancia controlada para queries directas
    # sin necesidad de JOIN con file_uploads
    financial_source = Column(Enum(FinancialSource), nullable=False)
    
    # Identificador de transacción proporcionado por el banco/sistema origen
    # Clave de negocio para conciliación y deduplicación
    transaction_id = Column(String(100), nullable=False, index=True)
    
    # Número de factura asociado (si aplica)
    # Nullable: no todas las transacciones tienen factura (ej: transferencias)
    invoice_number = Column(String(100), nullable=True, index=True)

    # -------------------------------------------------------------------------
    # Datos monetarios y de fecha
    # -------------------------------------------------------------------------
    
    # Fecha de la transacción según el banco/sistema origen
    # Tipo Date (sin hora) - estándar para transacciones financieras
    transaction_date = Column(Date, nullable=False)
    
    # Monto original en la moneda de origen
    # Numeric(15,2): 15 dígitos totales, 2 decimales - precisión monetaria
    # ⚠️ NUNCA usar Float para valores monetarios (errores de redondeo)
    amount_original = Column(Numeric(15, 2), nullable=False)
    
    # Moneda del monto original
    # Default: MXN (peso mexicano) - configurable según fuente
    currency_original = Column(Enum(Currency), default=Currency.MXN)

    # -------------------------------------------------------------------------
    # Conversión de moneda (opcional)
    # -------------------------------------------------------------------------
    
    # Monto convertido a moneda destino (ej: para reporting consolidado)
    # Nullable: solo se calcula si se requiere conversión
    amount_converted = Column(Numeric(15, 2), nullable=True)
    
    # Tasa de cambio aplicada para la conversión
    # Numeric(10,4): permite tasas como 18.5432 (4 decimales de precisión)
    exchange_rate = Column(Numeric(10, 4), nullable=True)
    
    # Moneda destino de la conversión
    currency_converted = Column(Enum(Currency), nullable=True)

    # -------------------------------------------------------------------------
    # Metadata descriptiva de la transacción
    # -------------------------------------------------------------------------
    
    # Nombre del cliente asociado a la transacción
    client_name = Column(String(255), nullable=True)
    
    # Referencia bancaria (número de operación, CLABE, etc.)
    bank_reference = Column(String(150), nullable=True)
    
    # Descripción libre proporcionada por el banco
    # Longitud 500: balance entre flexibilidad y rendimiento de indexación
    description = Column(String(500), nullable=True)
    
    # Nombre del banco de origen
    bank_name = Column(String(100), nullable=True)
    
    # Tipo de movimiento (cargo, abono, transferencia, etc.)
    movement_type = Column(String(50), nullable=True)

    # -------------------------------------------------------------------------
    # Estado de conciliación
    # -------------------------------------------------------------------------
    
    # Estado actual del proceso de conciliación
    # Default: PENDIENTE (requiere match manual o automático)
    payment_status = Column(
        Enum(PaymentStatus), 
        default=PaymentStatus.PENDIENTE
    )

    # -------------------------------------------------------------------------
    # Datos crudos y auditoría
    # -------------------------------------------------------------------------
    
    # Datos raw del archivo original (JSON o texto plano)
    # Permite re-procesamiento sin necesidad de re-cargar el archivo
    # Útil para debugging y auditoría forense
    raw_data = Column(Text, nullable=True)
    
    # Timestamp de creación del registro
    created_at = Column(DateTime, default=datetime.utcnow)

    # -------------------------------------------------------------------------
    # Relaciones ORM
    # -------------------------------------------------------------------------
    
    # Relación muchos-a-uno con FileUpload (archivo de origen)
    upload = relationship("FileUpload", back_populates="financial_records")
    
    # Relación uno-a-muchos con ReconciliationDetail
    # Permite almacenar múltiples intentos de conciliación por registro
    reconciliation_details = relationship(
        "ReconciliationDetail", 
        back_populates="financial_record"
    )


# =============================================================================
# MODELO: ExchangeRate
# Tabla de tasas de cambio históricas para conversión de moneda
# =============================================================================
class ExchangeRate(Base):
    """
    Almacena tasas de cambio históricas para conversión multicurrency.
    
    Responsabilidades:
    - Mantener historial de tasas para auditoría y reproducibilidad
    - Soportar conversiones retroactivas (transacciones pasadas)
    - Facilitar reporting en moneda consolidada
    
    Diseño: Tabla de referencia con validez temporal
    """
    __tablename__ = "exchange_rates"

    # -------------------------------------------------------------------------
    # Identificador
    # -------------------------------------------------------------------------
    
    # Identificador único autoincremental - Clave primaria
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)

    # -------------------------------------------------------------------------
    # Par de conversión
    # -------------------------------------------------------------------------
    
    # Moneda origen de la conversión
    from_currency = Column(Enum(Currency), nullable=False)
    
    # Moneda destino de la conversión
    to_currency = Column(Enum(Currency), nullable=False)
    
    # ⚠️ Considerar: agregar restricción UNIQUE(from_currency, to_currency, effective_date)
    # para evitar tasas duplicadas para el mismo par y fecha

    # -------------------------------------------------------------------------
    # Datos de tasa
    # -------------------------------------------------------------------------
    
    # Tasa de cambio aplicada
    # Numeric(10,4): precisión de 4 decimales (ej: 18.5432 MXN por USD)
    # Ejemplo: 1 USD = 18.5432 MXN → rate = 18.5432
    rate = Column(Numeric(10, 4), nullable=False)
    
    # Fecha de vigencia de la tasa
    # Permite consultar: "¿qué tasa aplicar para una transacción del 2024-01-15?"
    effective_date = Column(Date, nullable=False)

    # -------------------------------------------------------------------------
    # Auditoría
    # -------------------------------------------------------------------------
    
    # Timestamp de creación del registro de tasa
    # Útil para saber cuándo se cargó/actualizó la tasa
    created_at = Column(DateTime, default=datetime.utcnow)

    # -------------------------------------------------------------------------
    # Relaciones ORM
    # -------------------------------------------------------------------------
    # ⚠️ Considerar agregar relaciones si FinancialRecord referencia directamente
    # a ExchangeRate en lugar de almacenar rate y currency_converted denormalizados