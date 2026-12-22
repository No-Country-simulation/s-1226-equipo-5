--
-- PostgreSQL database dump
--


-- Dumped from database version 15.20
-- Dumped by pg_dump version 15.20

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: auditaction; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.auditaction AS ENUM (
    'REVISION',
    'APROBACION',
    'RECHAZO',
    'CORRECCION_DATOS',
    'ESCALADO'
);


ALTER TYPE public.auditaction OWNER TO postgres;

--
-- Name: currency; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.currency AS ENUM (
    'MXN',
    'ARS',
    'COP'
);


ALTER TYPE public.currency OWNER TO postgres;

--
-- Name: financial_source_type; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.financial_source_type AS ENUM (
    'SOURCE_A',
    'SOURCE_B'
);


ALTER TYPE public.financial_source_type OWNER TO postgres;

--
-- Name: financialsource; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.financialsource AS ENUM (
    'FUENTE_A',
    'FUENTE_B'
);


ALTER TYPE public.financialsource OWNER TO postgres;

--
-- Name: humandecision; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.humandecision AS ENUM (
    'APROBADO',
    'RECHAZADO',
    'CORREGIDO',
    'ESCALADO'
);


ALTER TYPE public.humandecision OWNER TO postgres;

--
-- Name: matchtype; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.matchtype AS ENUM (
    'EXACTA',
    'POR_REFERENCIA',
    'POR_IMPORTE',
    'POR_FECHA_IMPORTE',
    'DUPLICADO',
    'SIN_CORRESPONDENCIA'
);


ALTER TYPE public.matchtype OWNER TO postgres;

--
-- Name: paymentstatus; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.paymentstatus AS ENUM (
    'PENDIENTE',
    'CONCILIADO',
    'PARCIAL',
    'VENCIDO',
    'NO_IDENTIFICADO'
);


ALTER TYPE public.paymentstatus OWNER TO postgres;

--
-- Name: prioritylevel; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.prioritylevel AS ENUM (
    'BAJA',
    'MEDIA',
    'ALTA',
    'CRITICA'
);


ALTER TYPE public.prioritylevel OWNER TO postgres;

--
-- Name: reconciliationstatus; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.reconciliationstatus AS ENUM (
    'CONCILIADO_AUTOMATICAMENTE',
    'POSIBLE_COINCIDENCIA',
    'REQUIERE_REVISION',
    'DISCREPANCIA_DETECTADA',
    'PENDIENTE_CONCILIACION',
    'RECHAZADO'
);


ALTER TYPE public.reconciliationstatus OWNER TO postgres;

--
-- Name: roletype; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.roletype AS ENUM (
    'ADMIN_FINANCIERO',
    'ANALISTA_OPERACIONES'
);


ALTER TYPE public.roletype OWNER TO postgres;

--
-- Name: upload_batch_status; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.upload_batch_status AS ENUM (
    'COMPLETED',
    'COMPLETED_WITH_ERRORS',
    'FAILED'
);


ALTER TYPE public.upload_batch_status OWNER TO postgres;

--
-- Name: uploadstatus; Type: TYPE; Schema: public; Owner: postgres
--

CREATE TYPE public.uploadstatus AS ENUM (
    'PROCESANDO',
    'EXITOSO',
    'FALLIDO',
    'PARCIAL'
);


ALTER TYPE public.uploadstatus OWNER TO postgres;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: ai_analyses; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.ai_analyses (
    id integer NOT NULL,
    reconciliation_result_id integer NOT NULL,
    analysis_type character varying(50) NOT NULL,
    priority public.prioritylevel,
    explanation text NOT NULL,
    recommendation text,
    summary text,
    raw_gemini_response json,
    model_used character varying(50),
    tokens_used integer,
    analyzed_at timestamp without time zone NOT NULL
);


ALTER TABLE public.ai_analyses OWNER TO postgres;

--
-- Name: ai_analyses_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.ai_analyses_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.ai_analyses_id_seq OWNER TO postgres;

--
-- Name: ai_analyses_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.ai_analyses_id_seq OWNED BY public.ai_analyses.id;


--
-- Name: alembic_version; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);


ALTER TABLE public.alembic_version OWNER TO postgres;

--
-- Name: audit_logs; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.audit_logs (
    id integer NOT NULL,
    reconciliation_result_id integer NOT NULL,
    user_id integer NOT NULL,
    action public.auditaction NOT NULL,
    decision public.humandecision,
    observations text,
    previous_state json,
    new_state json,
    corrections_applied json,
    created_at timestamp without time zone NOT NULL
);


ALTER TABLE public.audit_logs OWNER TO postgres;

--
-- Name: audit_logs_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.audit_logs_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.audit_logs_id_seq OWNER TO postgres;

--
-- Name: audit_logs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.audit_logs_id_seq OWNED BY public.audit_logs.id;


--
-- Name: exchange_rates; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.exchange_rates (
    id integer NOT NULL,
    from_currency public.currency NOT NULL,
    to_currency public.currency NOT NULL,
    rate numeric(10,4) NOT NULL,
    effective_date date NOT NULL,
    created_at timestamp without time zone
);


ALTER TABLE public.exchange_rates OWNER TO postgres;

--
-- Name: exchange_rates_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.exchange_rates_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.exchange_rates_id_seq OWNER TO postgres;

--
-- Name: exchange_rates_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.exchange_rates_id_seq OWNED BY public.exchange_rates.id;


--
-- Name: file_uploads; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.file_uploads (
    id integer NOT NULL,
    file_name character varying(255) NOT NULL,
    file_reference character varying(100) NOT NULL,
    financial_source public.financialsource NOT NULL,
    uploaded_by integer NOT NULL,
    uploaded_at timestamp without time zone NOT NULL,
    status public.uploadstatus,
    total_rows integer,
    processed_rows integer,
    error_rows integer,
    error_message text
);


ALTER TABLE public.file_uploads OWNER TO postgres;

--
-- Name: file_uploads_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.file_uploads_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.file_uploads_id_seq OWNER TO postgres;

--
-- Name: file_uploads_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.file_uploads_id_seq OWNED BY public.file_uploads.id;


--
-- Name: financial_records; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.financial_records (
    id integer NOT NULL,
    upload_id integer NOT NULL,
    financial_source public.financialsource NOT NULL,
    transaction_id character varying(100) NOT NULL,
    invoice_number character varying(100),
    transaction_date date NOT NULL,
    amount_original numeric(15,2) NOT NULL,
    currency_original public.currency,
    amount_converted numeric(15,2),
    exchange_rate numeric(10,4),
    currency_converted public.currency,
    client_name character varying(255),
    bank_reference character varying(150),
    description character varying(500),
    bank_name character varying(100),
    movement_type character varying(50),
    payment_status public.paymentstatus,
    raw_data text,
    created_at timestamp without time zone
);


ALTER TABLE public.financial_records OWNER TO postgres;

--
-- Name: financial_records_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.financial_records_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.financial_records_id_seq OWNER TO postgres;

--
-- Name: financial_records_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.financial_records_id_seq OWNED BY public.financial_records.id;


--
-- Name: password_reset_tokens; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.password_reset_tokens (
    id integer NOT NULL,
    user_id integer NOT NULL,
    token_hash character varying NOT NULL,
    expires_at timestamp with time zone NOT NULL,
    used boolean,
    created_at timestamp with time zone DEFAULT now()
);


ALTER TABLE public.password_reset_tokens OWNER TO postgres;

--
-- Name: password_reset_tokens_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.password_reset_tokens_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.password_reset_tokens_id_seq OWNER TO postgres;

--
-- Name: password_reset_tokens_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.password_reset_tokens_id_seq OWNED BY public.password_reset_tokens.id;


--
-- Name: reconciliation_batches; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.reconciliation_batches (
    id integer NOT NULL,
    executed_at timestamp without time zone NOT NULL,
    total_pairs_analyzed integer,
    matched_exact integer,
    matched_possible integer,
    discrepancies integer,
    pending_review integer,
    duplicates_detected integer,
    unmatched_source_a integer,
    unmatched_source_b integer
);


ALTER TABLE public.reconciliation_batches OWNER TO postgres;

--
-- Name: reconciliation_batches_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.reconciliation_batches_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.reconciliation_batches_id_seq OWNER TO postgres;

--
-- Name: reconciliation_batches_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.reconciliation_batches_id_seq OWNED BY public.reconciliation_batches.id;


--
-- Name: reconciliation_details; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.reconciliation_details (
    id integer NOT NULL,
    result_id integer NOT NULL,
    financial_record_id integer NOT NULL,
    role character varying(20) NOT NULL
);


ALTER TABLE public.reconciliation_details OWNER TO postgres;

--
-- Name: reconciliation_details_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.reconciliation_details_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.reconciliation_details_id_seq OWNER TO postgres;

--
-- Name: reconciliation_details_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.reconciliation_details_id_seq OWNED BY public.reconciliation_details.id;


--
-- Name: reconciliation_results; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.reconciliation_results (
    id integer NOT NULL,
    batch_id integer NOT NULL,
    source_a_record_id integer,
    source_b_record_id integer,
    status public.reconciliationstatus NOT NULL,
    match_type public.matchtype,
    confidence_score numeric(5,2),
    amount_difference numeric(15,2),
    date_difference_days integer,
    reference_match character varying(50),
    explanation text,
    created_at timestamp without time zone,
    updated_at timestamp without time zone
);


ALTER TABLE public.reconciliation_results OWNER TO postgres;

--
-- Name: reconciliation_results_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.reconciliation_results_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.reconciliation_results_id_seq OWNER TO postgres;

--
-- Name: reconciliation_results_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.reconciliation_results_id_seq OWNED BY public.reconciliation_results.id;


--
-- Name: upload_batches; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.upload_batches (
    id uuid NOT NULL,
    filename character varying(255) NOT NULL,
    sheet_name character varying(100),
    source_type public.financial_source_type NOT NULL,
    status public.upload_batch_status NOT NULL,
    uploaded_by character varying(120) NOT NULL,
    uploaded_at timestamp with time zone NOT NULL,
    total_rows integer NOT NULL,
    valid_rows integer NOT NULL,
    error_rows integer NOT NULL,
    ready_for_reconciliation boolean NOT NULL,
    processing_summary jsonb
);


ALTER TABLE public.upload_batches OWNER TO postgres;

--
-- Name: COLUMN upload_batches.id; Type: COMMENT; Schema: public; Owner: postgres
--

COMMENT ON COLUMN public.upload_batches.id IS 'Identificador +¦nico del lote de carga (UUID v4).';


--
-- Name: COLUMN upload_batches.filename; Type: COMMENT; Schema: public; Owner: postgres
--

COMMENT ON COLUMN public.upload_batches.filename IS 'Nombre original del archivo cargado por el usuario.';


--
-- Name: COLUMN upload_batches.sheet_name; Type: COMMENT; Schema: public; Owner: postgres
--

COMMENT ON COLUMN public.upload_batches.sheet_name IS 'Nombre de la hoja de c+ílculo procesada (si aplica para Excel).';


--
-- Name: COLUMN upload_batches.source_type; Type: COMMENT; Schema: public; Owner: postgres
--

COMMENT ON COLUMN public.upload_batches.source_type IS 'Fuente de origen: Facturaci+¦n/CxC o Bancos/Pagos (RF-07).';


--
-- Name: COLUMN upload_batches.status; Type: COMMENT; Schema: public; Owner: postgres
--

COMMENT ON COLUMN public.upload_batches.status IS 'Estado actual del ciclo de vida del procesamiento del lote.';


--
-- Name: COLUMN upload_batches.uploaded_by; Type: COMMENT; Schema: public; Owner: postgres
--

COMMENT ON COLUMN public.upload_batches.uploaded_by IS 'Usuario o identificador que realiz+¦ la carga (auditor+¡a).';


--
-- Name: COLUMN upload_batches.uploaded_at; Type: COMMENT; Schema: public; Owner: postgres
--

COMMENT ON COLUMN public.upload_batches.uploaded_at IS 'Marca de tiempo UTC de la carga del archivo.';


--
-- Name: COLUMN upload_batches.total_rows; Type: COMMENT; Schema: public; Owner: postgres
--

COMMENT ON COLUMN public.upload_batches.total_rows IS 'Total de filas detectadas en el archivo fuente.';


--
-- Name: COLUMN upload_batches.valid_rows; Type: COMMENT; Schema: public; Owner: postgres
--

COMMENT ON COLUMN public.upload_batches.valid_rows IS 'Cantidad de filas que pasaron las validaciones de formato/negocio.';


--
-- Name: COLUMN upload_batches.error_rows; Type: COMMENT; Schema: public; Owner: postgres
--

COMMENT ON COLUMN public.upload_batches.error_rows IS 'Cantidad de filas rechazadas por errores de formato o negocio.';


--
-- Name: COLUMN upload_batches.ready_for_reconciliation; Type: COMMENT; Schema: public; Owner: postgres
--

COMMENT ON COLUMN public.upload_batches.ready_for_reconciliation IS 'Flag que indica si el lote est+í listo para el motor de conciliaci+¦n.';


--
-- Name: COLUMN upload_batches.processing_summary; Type: COMMENT; Schema: public; Owner: postgres
--

COMMENT ON COLUMN public.upload_batches.processing_summary IS 'Resumen JSON con detalles de errores y advertencias del procesamiento.';


--
-- Name: users; Type: TABLE; Schema: public; Owner: postgres
--

CREATE TABLE public.users (
    id integer NOT NULL,
    email character varying(150) NOT NULL,
    password_hash character varying(255) NOT NULL,
    full_name character varying(200) NOT NULL,
    role public.roletype NOT NULL,
    is_active boolean NOT NULL,
    created_at timestamp without time zone DEFAULT now() NOT NULL,
    updated_at timestamp without time zone
);


ALTER TABLE public.users OWNER TO postgres;

--
-- Name: users_id_seq; Type: SEQUENCE; Schema: public; Owner: postgres
--

CREATE SEQUENCE public.users_id_seq
    AS integer
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;


ALTER TABLE public.users_id_seq OWNER TO postgres;

--
-- Name: users_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: postgres
--

ALTER SEQUENCE public.users_id_seq OWNED BY public.users.id;


--
-- Name: ai_analyses id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.ai_analyses ALTER COLUMN id SET DEFAULT nextval('public.ai_analyses_id_seq'::regclass);


--
-- Name: audit_logs id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.audit_logs ALTER COLUMN id SET DEFAULT nextval('public.audit_logs_id_seq'::regclass);


--
-- Name: exchange_rates id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.exchange_rates ALTER COLUMN id SET DEFAULT nextval('public.exchange_rates_id_seq'::regclass);


--
-- Name: file_uploads id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.file_uploads ALTER COLUMN id SET DEFAULT nextval('public.file_uploads_id_seq'::regclass);


--
-- Name: financial_records id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.financial_records ALTER COLUMN id SET DEFAULT nextval('public.financial_records_id_seq'::regclass);


--
-- Name: password_reset_tokens id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.password_reset_tokens ALTER COLUMN id SET DEFAULT nextval('public.password_reset_tokens_id_seq'::regclass);


--
-- Name: reconciliation_batches id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.reconciliation_batches ALTER COLUMN id SET DEFAULT nextval('public.reconciliation_batches_id_seq'::regclass);


--
-- Name: reconciliation_details id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.reconciliation_details ALTER COLUMN id SET DEFAULT nextval('public.reconciliation_details_id_seq'::regclass);


--
-- Name: reconciliation_results id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.reconciliation_results ALTER COLUMN id SET DEFAULT nextval('public.reconciliation_results_id_seq'::regclass);


--
-- Name: users id; Type: DEFAULT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users ALTER COLUMN id SET DEFAULT nextval('public.users_id_seq'::regclass);


--
-- Data for Name: ai_analyses; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.ai_analyses (id, reconciliation_result_id, analysis_type, priority, explanation, recommendation, summary, raw_gemini_response, model_used, tokens_used, analyzed_at) FROM stdin;
\.


--
-- Data for Name: alembic_version; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.alembic_version (version_num) FROM stdin;
b0553b0235d8
\.


--
-- Data for Name: audit_logs; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.audit_logs (id, reconciliation_result_id, user_id, action, decision, observations, previous_state, new_state, corrections_applied, created_at) FROM stdin;
\.


--
-- Data for Name: exchange_rates; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.exchange_rates (id, from_currency, to_currency, rate, effective_date, created_at) FROM stdin;
\.


--
-- Data for Name: file_uploads; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.file_uploads (id, file_name, file_reference, financial_source, uploaded_by, uploaded_at, status, total_rows, processed_rows, error_rows, error_message) FROM stdin;
4	operaciones_sistema.csv	OPERACIONES_SISTEMA_001	FUENTE_A	3	2026-12-18 20:18:28.525381	EXITOSO	150	150	0	\N
5	extracto_bancario.csv	EXTRACTO_BANCARIO_001	FUENTE_B	3	2026-12-18 20:18:28.831516	PARCIAL	100	99	1	\N
\.


--
-- Data for Name: financial_records; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.financial_records (id, upload_id, financial_source, transaction_id, invoice_number, transaction_date, amount_original, currency_original, amount_converted, exchange_rate, currency_converted, client_name, bank_reference, description, bank_name, movement_type, payment_status, raw_data, created_at) FROM stdin;
239	4	FUENTE_A	OP-00001	FACT-0001	2026-10-25	475406.44	MXN	\N	\N	\N	Alvarado-Laureano	FACT-0001	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00001", "fecha": "2026-10-25", "cliente": "Alvarado-Laureano", "importe": 475406.44, "referencia": "FACT-0001", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
240	4	FUENTE_A	OP-00002	FACT-0002	2026-10-05	299730.58	MXN	\N	\N	\N	Grupo Ch+ívez y Canales	FACT-0002	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00002", "fecha": "2026-10-05", "cliente": "Grupo Ch+ívez y Canales", "importe": 299730.58, "referencia": "FACT-0002", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
241	4	FUENTE_A	OP-00003	FACT-0003	2026-09-24	50887.48	MXN	\N	\N	\N	Villanueva-Pichardo	FACT-0003	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00003", "fecha": "2026-09-24", "cliente": "Villanueva-Pichardo", "importe": 50887.48, "referencia": "FACT-0003", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
242	4	FUENTE_A	OP-00004	FACT-0004	2026-09-19	167520.60	MXN	\N	\N	\N	Anguiano A.C.	FACT-0004	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00004", "fecha": "2026-09-19", "cliente": "Anguiano A.C.", "importe": 167520.6, "referencia": "FACT-0004", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
243	4	FUENTE_A	OP-00005	FACT-0005	2026-11-24	29149.38	MXN	\N	\N	\N	Grupo Santiago y Zarate	FACT-0005	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00005", "fecha": "2026-11-24", "cliente": "Grupo Santiago y Zarate", "importe": 29149.38, "referencia": "FACT-0005", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
244	4	FUENTE_A	OP-00006	FACT-0006	2026-11-16	106957.22	MXN	\N	\N	\N	Valent+¡n S.A.	FACT-0006	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00006", "fecha": "2026-11-16", "cliente": "Valent+¡n S.A.", "importe": 106957.22, "referencia": "FACT-0006", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
245	4	FUENTE_A	OP-00007	FACT-0007	2026-11-25	309123.27	MXN	\N	\N	\N	Garay, Rangel y Villalpando	FACT-0007	Herramientas el+®ctricas	\N	\N	\N	{"id_operacion": "OP-00007", "fecha": "2026-11-25", "cliente": "Garay, Rangel y Villalpando", "importe": 309123.27, "referencia": "FACT-0007", "descripcion": "Herramientas el+®ctricas"}	2026-12-18 20:18:28.525381
246	4	FUENTE_A	OP-00008	FACT-0008	2026-11-24	4526.09	MXN	\N	\N	\N	Proyectos Aguayo, Crespo y Pichardo	FACT-0008	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00008", "fecha": "2026-11-24", "cliente": "Proyectos Aguayo, Crespo y Pichardo", "importe": 4526.09, "referencia": "FACT-0008", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
247	4	FUENTE_A	OP-00009	FACT-0009	2026-10-28	262862.56	MXN	\N	\N	\N	Ledesma-Cort+®s S.A.	FACT-0009	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00009", "fecha": "2026-10-28", "cliente": "Ledesma-Cort+®s S.A.", "importe": 262862.56, "referencia": "FACT-0009", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
248	4	FUENTE_A	OP-00010	FACT-0010	2026-11-04	24286.17	MXN	\N	\N	\N	Canales-Caballero S.C.	FACT-0010	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00010", "fecha": "2026-11-04", "cliente": "Canales-Caballero S.C.", "importe": 24286.17, "referencia": "FACT-0010", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
249	4	FUENTE_A	OP-00011	FACT-0011	2026-09-27	117152.90	MXN	\N	\N	\N	Mu+¦oz-Monta+¦ez	FACT-0011	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00011", "fecha": "2026-09-27", "cliente": "Mu+¦oz-Monta+¦ez", "importe": 117152.9, "referencia": "FACT-0011", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
250	4	FUENTE_A	OP-00012	FACT-0012	2026-10-30	309574.62	MXN	\N	\N	\N	Proyectos Armas, Rico y Ter+ín	FACT-0012	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00012", "fecha": "2026-10-30", "cliente": "Proyectos Armas, Rico y Ter+ín", "importe": 309574.62, "referencia": "FACT-0012", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
251	4	FUENTE_A	OP-00013	FACT-0013	2026-10-22	491632.21	MXN	\N	\N	\N	Ochoa-Berr+¡os	FACT-0013	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00013", "fecha": "2026-10-22", "cliente": "Ochoa-Berr+¡os", "importe": 491632.21, "referencia": "FACT-0013", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
252	4	FUENTE_A	OP-00014	FACT-0014	2026-12-13	430110.26	MXN	\N	\N	\N	Proyectos N+íjera, V+®lez y Espinosa	FACT-0014	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00014", "fecha": "2026-12-13", "cliente": "Proyectos N+íjera, V+®lez y Espinosa", "importe": 430110.26, "referencia": "FACT-0014", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
253	4	FUENTE_A	OP-00015	FACT-0015	2026-11-25	225799.13	MXN	\N	\N	\N	Armenta-Gil	FACT-0015	Herramientas el+®ctricas	\N	\N	\N	{"id_operacion": "OP-00015", "fecha": "2026-11-25", "cliente": "Armenta-Gil", "importe": 225799.13, "referencia": "FACT-0015", "descripcion": "Herramientas el+®ctricas"}	2026-12-18 20:18:28.525381
254	4	FUENTE_A	OP-00016	FACT-0016	2026-12-12	471158.68	MXN	\N	\N	\N	Despacho Gonzales, Campos y Olivares	FACT-0016	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00016", "fecha": "2026-12-12", "cliente": "Despacho Gonzales, Campos y Olivares", "importe": 471158.68, "referencia": "FACT-0016", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
255	4	FUENTE_A	OP-00017	FACT-0017	2026-12-07	8967.16	MXN	\N	\N	\N	Club Nava, Curiel y Nev+írez	FACT-0017	Herramientas el+®ctricas	\N	\N	\N	{"id_operacion": "OP-00017", "fecha": "2026-12-07", "cliente": "Club Nava, Curiel y Nev+írez", "importe": 8967.16, "referencia": "FACT-0017", "descripcion": "Herramientas el+®ctricas"}	2026-12-18 20:18:28.525381
256	4	FUENTE_A	OP-00018	FACT-0018	2026-09-23	121271.71	MXN	\N	\N	\N	Fuentes-Jaramillo e Hijos	FACT-0018	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00018", "fecha": "2026-09-23", "cliente": "Fuentes-Jaramillo e Hijos", "importe": 121271.71, "referencia": "FACT-0018", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
257	4	FUENTE_A	OP-00019	FACT-0019	2026-10-06	305388.33	MXN	\N	\N	\N	de la Torre-Tejeda	FACT-0019	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00019", "fecha": "2026-10-06", "cliente": "de la Torre-Tejeda", "importe": 305388.33, "referencia": "FACT-0019", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
258	4	FUENTE_A	OP-00020	FACT-0020	2026-11-11	454750.88	MXN	\N	\N	\N	Grupo R+¡os y Ojeda	FACT-0020	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00020", "fecha": "2026-11-11", "cliente": "Grupo R+¡os y Ojeda", "importe": 454750.88, "referencia": "FACT-0020", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
259	4	FUENTE_A	OP-00021	FACT-0021	2026-10-27	331598.62	MXN	\N	\N	\N	Laboratorios Vald+®s, Gaona y Mel+®ndez	FACT-0021	Herramientas el+®ctricas	\N	\N	\N	{"id_operacion": "OP-00021", "fecha": "2026-10-27", "cliente": "Laboratorios Vald+®s, Gaona y Mel+®ndez", "importe": 331598.62, "referencia": "FACT-0021", "descripcion": "Herramientas el+®ctricas"}	2026-12-18 20:18:28.525381
260	4	FUENTE_A	OP-00022	FACT-0022	2026-12-10	104762.89	MXN	\N	\N	\N	Gir+¦n y Asociados	FACT-0022	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00022", "fecha": "2026-12-10", "cliente": "Gir+¦n y Asociados", "importe": 104762.89, "referencia": "FACT-0022", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
261	4	FUENTE_A	OP-00023	FACT-0023	2026-10-23	16625.33	MXN	\N	\N	\N	Mata S.C.	FACT-0023	Herramientas el+®ctricas	\N	\N	\N	{"id_operacion": "OP-00023", "fecha": "2026-10-23", "cliente": "Mata S.C.", "importe": 16625.33, "referencia": "FACT-0023", "descripcion": "Herramientas el+®ctricas"}	2026-12-18 20:18:28.525381
262	4	FUENTE_A	OP-00024	FACT-0024	2026-11-02	469809.97	MXN	\N	\N	\N	Despacho Galarza, Valverde y Mascare+¦as	FACT-0024	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00024", "fecha": "2026-11-02", "cliente": "Despacho Galarza, Valverde y Mascare+¦as", "importe": 469809.97, "referencia": "FACT-0024", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
263	4	FUENTE_A	OP-00025	FACT-0025	2026-12-02	363908.73	MXN	\N	\N	\N	Laboratorios Sanabria y Ortiz	FACT-0025	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00025", "fecha": "2026-12-02", "cliente": "Laboratorios Sanabria y Ortiz", "importe": 363908.73, "referencia": "FACT-0025", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
264	4	FUENTE_A	OP-00026	FACT-0026	2026-10-05	285651.54	MXN	\N	\N	\N	Collazo y Jaimes S.A.	FACT-0026	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00026", "fecha": "2026-10-05", "cliente": "Collazo y Jaimes S.A.", "importe": 285651.54, "referencia": "FACT-0026", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
265	4	FUENTE_A	OP-00027	FACT-0027	2026-10-15	163339.84	MXN	\N	\N	\N	Laboratorios Valent+¡n y Tijerina	FACT-0027	Material el+®ctrico	\N	\N	\N	{"id_operacion": "OP-00027", "fecha": "2026-10-15", "cliente": "Laboratorios Valent+¡n y Tijerina", "importe": 163339.84, "referencia": "FACT-0027", "descripcion": "Material el+®ctrico"}	2026-12-18 20:18:28.525381
266	4	FUENTE_A	OP-00028	FACT-0028	2026-09-25	270306.37	MXN	\N	\N	\N	Laboratorios Viera, Porras y Vergara	FACT-0028	Herramientas el+®ctricas	\N	\N	\N	{"id_operacion": "OP-00028", "fecha": "2026-09-25", "cliente": "Laboratorios Viera, Porras y Vergara", "importe": 270306.37, "referencia": "FACT-0028", "descripcion": "Herramientas el+®ctricas"}	2026-12-18 20:18:28.525381
267	4	FUENTE_A	OP-00029	FACT-0029	2026-09-18	141186.32	MXN	\N	\N	\N	N+íjera, Gaona y Chavarr+¡a	FACT-0029	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00029", "fecha": "2026-09-18", "cliente": "N+íjera, Gaona y Chavarr+¡a", "importe": 141186.32, "referencia": "FACT-0029", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
268	4	FUENTE_A	OP-00030	FACT-0030	2026-11-05	148840.48	MXN	\N	\N	\N	Bustos y Arreola y Asociados	FACT-0030	Material el+®ctrico	\N	\N	\N	{"id_operacion": "OP-00030", "fecha": "2026-11-05", "cliente": "Bustos y Arreola y Asociados", "importe": 148840.48, "referencia": "FACT-0030", "descripcion": "Material el+®ctrico"}	2026-12-18 20:18:28.525381
269	4	FUENTE_A	OP-00031	FACT-0031	2026-10-12	8802.57	MXN	\N	\N	\N	Corral-Crespo	FACT-0031	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00031", "fecha": "2026-10-12", "cliente": "Corral-Crespo", "importe": 8802.57, "referencia": "FACT-0031", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
270	4	FUENTE_A	OP-00032	FACT-0032	2026-09-19	198045.88	MXN	\N	\N	\N	Ybarra, Barela y Olmos	FACT-0032	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00032", "fecha": "2026-09-19", "cliente": "Ybarra, Barela y Olmos", "importe": 198045.88, "referencia": "FACT-0032", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
271	4	FUENTE_A	OP-00033	FACT-0033	2026-12-05	100222.36	MXN	\N	\N	\N	Ybarra, Rocha y Tafoya	FACT-0033	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00033", "fecha": "2026-12-05", "cliente": "Ybarra, Rocha y Tafoya", "importe": 100222.36, "referencia": "FACT-0033", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
272	4	FUENTE_A	OP-00034	FACT-0034	2026-11-11	385863.90	MXN	\N	\N	\N	Industrias Alba, Carrero y Ter+ín	FACT-0034	Material el+®ctrico	\N	\N	\N	{"id_operacion": "OP-00034", "fecha": "2026-11-11", "cliente": "Industrias Alba, Carrero y Ter+ín", "importe": 385863.9, "referencia": "FACT-0034", "descripcion": "Material el+®ctrico"}	2026-12-18 20:18:28.525381
273	4	FUENTE_A	OP-00035	FACT-0035	2026-11-05	457564.88	MXN	\N	\N	\N	Proyectos Molina, Carrasco y Lozada	FACT-0035	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00035", "fecha": "2026-11-05", "cliente": "Proyectos Molina, Carrasco y Lozada", "importe": 457564.88, "referencia": "FACT-0035", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
274	4	FUENTE_A	OP-00036	FACT-0036	2026-10-05	225275.89	MXN	\N	\N	\N	Cotto, Rend+¦n y Acosta	FACT-0036	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00036", "fecha": "2026-10-05", "cliente": "Cotto, Rend+¦n y Acosta", "importe": 225275.89, "referencia": "FACT-0036", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
275	4	FUENTE_A	OP-00037	FACT-0037	2026-10-29	186038.31	MXN	\N	\N	\N	Industrias Dom+¡nguez, Sarabia y Caraballo	FACT-0037	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00037", "fecha": "2026-10-29", "cliente": "Industrias Dom+¡nguez, Sarabia y Caraballo", "importe": 186038.31, "referencia": "FACT-0037", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
276	4	FUENTE_A	OP-00038	FACT-0038	2026-09-19	333295.26	MXN	\N	\N	\N	Proyectos Sarabia, Far+¡as y Corral	FACT-0038	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00038", "fecha": "2026-09-19", "cliente": "Proyectos Sarabia, Far+¡as y Corral", "importe": 333295.26, "referencia": "FACT-0038", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
277	4	FUENTE_A	OP-00039	FACT-0039	2026-09-21	443719.16	MXN	\N	\N	\N	Cuellar-Tirado y Asociados	FACT-0039	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00039", "fecha": "2026-09-21", "cliente": "Cuellar-Tirado y Asociados", "importe": 443719.16, "referencia": "FACT-0039", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
278	4	FUENTE_A	OP-00040	FACT-0040	2026-10-30	356909.15	MXN	\N	\N	\N	Zamudio S.A. de C.V.	FACT-0040	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00040", "fecha": "2026-10-30", "cliente": "Zamudio S.A. de C.V.", "importe": 356909.15, "referencia": "FACT-0040", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
279	4	FUENTE_A	OP-00041	FACT-0041	2026-12-11	281077.32	MXN	\N	\N	\N	Almaraz y Carrasco S.A. de C.V.	FACT-0041	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00041", "fecha": "2026-12-11", "cliente": "Almaraz y Carrasco S.A. de C.V.", "importe": 281077.32, "referencia": "FACT-0041", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
280	4	FUENTE_A	OP-00042	FACT-0042	2026-12-02	247404.00	MXN	\N	\N	\N	Grupo Baeza, Guajardo y Valverde	FACT-0042	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00042", "fecha": "2026-12-02", "cliente": "Grupo Baeza, Guajardo y Valverde", "importe": 247404.0, "referencia": "FACT-0042", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
281	4	FUENTE_A	OP-00043	FACT-0043	2026-09-28	214342.97	MXN	\N	\N	\N	Briones-Ruelas	FACT-0043	Herramientas el+®ctricas	\N	\N	\N	{"id_operacion": "OP-00043", "fecha": "2026-09-28", "cliente": "Briones-Ruelas", "importe": 214342.97, "referencia": "FACT-0043", "descripcion": "Herramientas el+®ctricas"}	2026-12-18 20:18:28.525381
282	4	FUENTE_A	OP-00044	FACT-0044	2026-09-30	101657.88	MXN	\N	\N	\N	Tejada-Castillo	FACT-0044	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00044", "fecha": "2026-09-30", "cliente": "Tejada-Castillo", "importe": 101657.88, "referencia": "FACT-0044", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
283	4	FUENTE_A	OP-00045	FACT-0045	2026-10-25	282074.51	MXN	\N	\N	\N	Laboratorios Rold+ín-Ulloa	FACT-0045	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00045", "fecha": "2026-10-25", "cliente": "Laboratorios Rold+ín-Ulloa", "importe": 282074.51, "referencia": "FACT-0045", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
284	4	FUENTE_A	OP-00046	FACT-0046	2026-11-23	302604.27	MXN	\N	\N	\N	Corporacin Su+írez-Zepeda	FACT-0046	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00046", "fecha": "2026-11-23", "cliente": "Corporacin Su+írez-Zepeda", "importe": 302604.27, "referencia": "FACT-0046", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
285	4	FUENTE_A	OP-00047	FACT-0047	2026-11-03	102327.55	MXN	\N	\N	\N	Galarza, Tirado y Fern+índez	FACT-0047	Material el+®ctrico	\N	\N	\N	{"id_operacion": "OP-00047", "fecha": "2026-11-03", "cliente": "Galarza, Tirado y Fern+índez", "importe": 102327.55, "referencia": "FACT-0047", "descripcion": "Material el+®ctrico"}	2026-12-18 20:18:28.525381
286	4	FUENTE_A	OP-00048	FACT-0048	2026-11-14	299833.87	MXN	\N	\N	\N	Club Ni+¦o, Quezada y Sierra	FACT-0048	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00048", "fecha": "2026-11-14", "cliente": "Club Ni+¦o, Quezada y Sierra", "importe": 299833.87, "referencia": "FACT-0048", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
287	4	FUENTE_A	OP-00049	FACT-0049	2026-09-21	440353.45	MXN	\N	\N	\N	Cas+írez y Guti+®rrez S.A.	FACT-0049	Herramientas el+®ctricas	\N	\N	\N	{"id_operacion": "OP-00049", "fecha": "2026-09-21", "cliente": "Cas+írez y Guti+®rrez S.A.", "importe": 440353.45, "referencia": "FACT-0049", "descripcion": "Herramientas el+®ctricas"}	2026-12-18 20:18:28.525381
288	4	FUENTE_A	OP-00050	FACT-0050	2026-11-01	148521.21	MXN	\N	\N	\N	Mireles-Alonso	FACT-0050	Material el+®ctrico	\N	\N	\N	{"id_operacion": "OP-00050", "fecha": "2026-11-01", "cliente": "Mireles-Alonso", "importe": 148521.21, "referencia": "FACT-0050", "descripcion": "Material el+®ctrico"}	2026-12-18 20:18:28.525381
289	4	FUENTE_A	OP-00051	FACT-0051	2026-12-10	228810.75	MXN	\N	\N	\N	Industrias Garay y Aguilar	FACT-0051	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00051", "fecha": "2026-12-10", "cliente": "Industrias Garay y Aguilar", "importe": 228810.75, "referencia": "FACT-0051", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
290	4	FUENTE_A	OP-00052	FACT-0052	2026-11-02	208838.46	MXN	\N	\N	\N	Bahena-Gir+¦n	FACT-0052	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00052", "fecha": "2026-11-02", "cliente": "Bahena-Gir+¦n", "importe": 208838.46, "referencia": "FACT-0052", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
291	4	FUENTE_A	OP-00053	FACT-0053	2026-10-02	162848.17	MXN	\N	\N	\N	Aparicio-Men+®ndez	FACT-0053	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00053", "fecha": "2026-10-02", "cliente": "Aparicio-Men+®ndez", "importe": 162848.17, "referencia": "FACT-0053", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
292	4	FUENTE_A	OP-00054	FACT-0054	2026-09-18	159683.73	MXN	\N	\N	\N	Serrano-Granados	FACT-0054	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00054", "fecha": "2026-09-18", "cliente": "Serrano-Granados", "importe": 159683.73, "referencia": "FACT-0054", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
293	4	FUENTE_A	OP-00055	FACT-0055	2026-12-15	114739.65	MXN	\N	\N	\N	Laboratorios Ruelas, Gallegos y Tirado	FACT-0055	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00055", "fecha": "2026-12-15", "cliente": "Laboratorios Ruelas, Gallegos y Tirado", "importe": 114739.65, "referencia": "FACT-0055", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
294	4	FUENTE_A	OP-00056	FACT-0056	2026-09-30	430504.56	MXN	\N	\N	\N	Laboratorios V+ísquez-Vel+ízquez	FACT-0056	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00056", "fecha": "2026-09-30", "cliente": "Laboratorios V+ísquez-Vel+ízquez", "importe": 430504.56, "referencia": "FACT-0056", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
295	4	FUENTE_A	OP-00057	FACT-0057	2026-10-07	255862.90	MXN	\N	\N	\N	Guerra y Rojas y Asociados	FACT-0057	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00057", "fecha": "2026-10-07", "cliente": "Guerra y Rojas y Asociados", "importe": 255862.9, "referencia": "FACT-0057", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
296	4	FUENTE_A	OP-00058	FACT-0058	2026-10-15	111831.80	MXN	\N	\N	\N	Espinal, Cabrera y Calder+¦n	FACT-0058	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00058", "fecha": "2026-10-15", "cliente": "Espinal, Cabrera y Calder+¦n", "importe": 111831.8, "referencia": "FACT-0058", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
297	4	FUENTE_A	OP-00059	FACT-0059	2026-11-02	122818.64	MXN	\N	\N	\N	Moreno, Pi+¦a y Partida	FACT-0059	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00059", "fecha": "2026-11-02", "cliente": "Moreno, Pi+¦a y Partida", "importe": 122818.64, "referencia": "FACT-0059", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
298	4	FUENTE_A	OP-00060	FACT-0060	2026-11-14	259876.52	MXN	\N	\N	\N	Ayala y Calvillo A.C.	FACT-0060	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00060", "fecha": "2026-11-14", "cliente": "Ayala y Calvillo A.C.", "importe": 259876.52, "referencia": "FACT-0060", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
299	4	FUENTE_A	OP-00061	FACT-0061	2026-10-25	182451.17	MXN	\N	\N	\N	Mojica, Cardona y Guzm+ín	FACT-0061	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00061", "fecha": "2026-10-25", "cliente": "Mojica, Cardona y Guzm+ín", "importe": 182451.17, "referencia": "FACT-0061", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
300	4	FUENTE_A	OP-00062	FACT-0062	2026-10-19	481261.20	MXN	\N	\N	\N	Grupo Ter+ín y Rangel	FACT-0062	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00062", "fecha": "2026-10-19", "cliente": "Grupo Ter+ín y Rangel", "importe": 481261.2, "referencia": "FACT-0062", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
301	4	FUENTE_A	OP-00063	FACT-0063	2026-11-07	249127.00	MXN	\N	\N	\N	Club Elizondo-Leiva	FACT-0063	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00063", "fecha": "2026-11-07", "cliente": "Club Elizondo-Leiva", "importe": 249127.0, "referencia": "FACT-0063", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
302	4	FUENTE_A	OP-00064	FACT-0064	2026-10-21	19406.59	MXN	\N	\N	\N	Haro y Ben+¡tez S.C.	FACT-0064	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00064", "fecha": "2026-10-21", "cliente": "Haro y Ben+¡tez S.C.", "importe": 19406.59, "referencia": "FACT-0064", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
303	4	FUENTE_A	OP-00065	FACT-0065	2026-12-14	251836.83	MXN	\N	\N	\N	Arteaga-Toledo	FACT-0065	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00065", "fecha": "2026-12-14", "cliente": "Arteaga-Toledo", "importe": 251836.83, "referencia": "FACT-0065", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
304	4	FUENTE_A	OP-00066	FACT-0066	2026-09-20	140044.59	MXN	\N	\N	\N	Cab+ín y Asociados	FACT-0066	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00066", "fecha": "2026-09-20", "cliente": "Cab+ín y Asociados", "importe": 140044.59, "referencia": "FACT-0066", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
305	4	FUENTE_A	OP-00067	FACT-0067	2026-12-15	120541.38	MXN	\N	\N	\N	Grupo Palomo y Ruelas	FACT-0067	Herramientas el+®ctricas	\N	\N	\N	{"id_operacion": "OP-00067", "fecha": "2026-12-15", "cliente": "Grupo Palomo y Ruelas", "importe": 120541.38, "referencia": "FACT-0067", "descripcion": "Herramientas el+®ctricas"}	2026-12-18 20:18:28.525381
306	4	FUENTE_A	OP-00068	FACT-0068	2026-10-24	245236.93	MXN	\N	\N	\N	Gallardo y Pacheco A.C.	FACT-0068	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00068", "fecha": "2026-10-24", "cliente": "Gallardo y Pacheco A.C.", "importe": 245236.93, "referencia": "FACT-0068", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
307	4	FUENTE_A	OP-00069	FACT-0069	2026-11-14	296755.67	MXN	\N	\N	\N	Club Acevedo-Orellana	FACT-0069	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00069", "fecha": "2026-11-14", "cliente": "Club Acevedo-Orellana", "importe": 296755.67, "referencia": "FACT-0069", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
308	4	FUENTE_A	OP-00070	FACT-0070	2026-10-02	185457.57	MXN	\N	\N	\N	Proyectos Renter+¡a, Lira y Pi+¦a	FACT-0070	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00070", "fecha": "2026-10-02", "cliente": "Proyectos Renter+¡a, Lira y Pi+¦a", "importe": 185457.57, "referencia": "FACT-0070", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
309	4	FUENTE_A	OP-00071	FACT-0071	2026-11-08	184523.78	MXN	\N	\N	\N	Correa y Espinal S.A. de C.V.	FACT-0071	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00071", "fecha": "2026-11-08", "cliente": "Correa y Espinal S.A. de C.V.", "importe": 184523.78, "referencia": "FACT-0071", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
310	4	FUENTE_A	OP-00072	FACT-0072	2026-10-07	200013.40	MXN	\N	\N	\N	Despacho Venegas y Torres	FACT-0072	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00072", "fecha": "2026-10-07", "cliente": "Despacho Venegas y Torres", "importe": 200013.4, "referencia": "FACT-0072", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
311	4	FUENTE_A	OP-00073	FACT-0073	2026-11-30	417815.95	MXN	\N	\N	\N	Mart+¡nez A.C.	FACT-0073	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00073", "fecha": "2026-11-30", "cliente": "Mart+¡nez A.C.", "importe": 417815.95, "referencia": "FACT-0073", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
312	4	FUENTE_A	OP-00074	FACT-0074	2026-10-18	94072.74	MXN	\N	\N	\N	Viera S.C.	FACT-0074	Material el+®ctrico	\N	\N	\N	{"id_operacion": "OP-00074", "fecha": "2026-10-18", "cliente": "Viera S.C.", "importe": 94072.74, "referencia": "FACT-0074", "descripcion": "Material el+®ctrico"}	2026-12-18 20:18:28.525381
313	4	FUENTE_A	OP-00075	FACT-0075	2026-12-13	295855.58	MXN	\N	\N	\N	Despacho Sauceda-Blanco	FACT-0075	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00075", "fecha": "2026-12-13", "cliente": "Despacho Sauceda-Blanco", "importe": 295855.58, "referencia": "FACT-0075", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
314	4	FUENTE_A	OP-00076	FACT-0076	2026-11-10	9277.33	MXN	\N	\N	\N	Despacho Y+í+¦ez-Barreto	FACT-0076	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00076", "fecha": "2026-11-10", "cliente": "Despacho Y+í+¦ez-Barreto", "importe": 9277.33, "referencia": "FACT-0076", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
315	4	FUENTE_A	OP-00077	FACT-0077	2026-11-27	174984.33	MXN	\N	\N	\N	Club Casares y Vargas	FACT-0077	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00077", "fecha": "2026-11-27", "cliente": "Club Casares y Vargas", "importe": 174984.33, "referencia": "FACT-0077", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
316	4	FUENTE_A	OP-00078	FACT-0078	2026-10-25	470321.11	MXN	\N	\N	\N	Industrias Villegas y Arenas	FACT-0078	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00078", "fecha": "2026-10-25", "cliente": "Industrias Villegas y Arenas", "importe": 470321.11, "referencia": "FACT-0078", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
317	4	FUENTE_A	OP-00079	FACT-0079	2026-09-25	419017.34	MXN	\N	\N	\N	Perea-Vergara	FACT-0079	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00079", "fecha": "2026-09-25", "cliente": "Perea-Vergara", "importe": 419017.34, "referencia": "FACT-0079", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
318	4	FUENTE_A	OP-00080	FACT-0080	2026-10-20	57623.29	MXN	\N	\N	\N	Ibarra-Flores e Hijos	FACT-0080	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00080", "fecha": "2026-10-20", "cliente": "Ibarra-Flores e Hijos", "importe": 57623.29, "referencia": "FACT-0080", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
319	4	FUENTE_A	OP-00081	FACT-0081	2026-11-15	438792.34	MXN	\N	\N	\N	Griego-Jaimes S.C.	FACT-0081	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00081", "fecha": "2026-11-15", "cliente": "Griego-Jaimes S.C.", "importe": 438792.34, "referencia": "FACT-0081", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
320	4	FUENTE_A	OP-00082	FACT-0082	2026-12-09	330332.04	MXN	\N	\N	\N	Laboratorios Mac+¡as-Reyna	FACT-0082	Herramientas el+®ctricas	\N	\N	\N	{"id_operacion": "OP-00082", "fecha": "2026-12-09", "cliente": "Laboratorios Mac+¡as-Reyna", "importe": 330332.04, "referencia": "FACT-0082", "descripcion": "Herramientas el+®ctricas"}	2026-12-18 20:18:28.525381
321	4	FUENTE_A	OP-00083	FACT-0083	2026-10-17	131153.76	MXN	\N	\N	\N	Beltr+ín-Aguirre S.C.	FACT-0083	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00083", "fecha": "2026-10-17", "cliente": "Beltr+ín-Aguirre S.C.", "importe": 131153.76, "referencia": "FACT-0083", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
322	4	FUENTE_A	OP-00084	FACT-0084	2026-10-29	482744.26	MXN	\N	\N	\N	Benavides-Terrazas	FACT-0084	Material el+®ctrico	\N	\N	\N	{"id_operacion": "OP-00084", "fecha": "2026-10-29", "cliente": "Benavides-Terrazas", "importe": 482744.26, "referencia": "FACT-0084", "descripcion": "Material el+®ctrico"}	2026-12-18 20:18:28.525381
323	4	FUENTE_A	OP-00085	FACT-0085	2026-11-09	441435.54	MXN	\N	\N	\N	Industrias Jaimes y Centeno	FACT-0085	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00085", "fecha": "2026-11-09", "cliente": "Industrias Jaimes y Centeno", "importe": 441435.54, "referencia": "FACT-0085", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
324	4	FUENTE_A	OP-00086	FACT-0086	2026-12-07	140156.80	MXN	\N	\N	\N	Barrientos-Guevara S.A. de C.V.	FACT-0086	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00086", "fecha": "2026-12-07", "cliente": "Barrientos-Guevara S.A. de C.V.", "importe": 140156.8, "referencia": "FACT-0086", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
325	4	FUENTE_A	OP-00087	FACT-0087	2026-10-29	423483.91	MXN	\N	\N	\N	Grupo Quezada, T+¦rrez y Madrid	FACT-0087	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00087", "fecha": "2026-10-29", "cliente": "Grupo Quezada, T+¦rrez y Madrid", "importe": 423483.91, "referencia": "FACT-0087", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
326	4	FUENTE_A	OP-00088	FACT-0088	2026-11-22	202849.56	MXN	\N	\N	\N	Urrutia S.A. de C.V.	FACT-0088	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00088", "fecha": "2026-11-22", "cliente": "Urrutia S.A. de C.V.", "importe": 202849.56, "referencia": "FACT-0088", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
327	4	FUENTE_A	OP-00089	FACT-0089	2026-11-22	425613.30	MXN	\N	\N	\N	Cervantes-Jaime	FACT-0089	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00089", "fecha": "2026-11-22", "cliente": "Cervantes-Jaime", "importe": 425613.3, "referencia": "FACT-0089", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
328	4	FUENTE_A	OP-00090	FACT-0090	2026-10-05	392884.98	MXN	\N	\N	\N	Carbajal-Uribe	FACT-0090	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00090", "fecha": "2026-10-05", "cliente": "Carbajal-Uribe", "importe": 392884.98, "referencia": "FACT-0090", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
329	4	FUENTE_A	OP-00091	FACT-0091	2026-09-18	332087.38	MXN	\N	\N	\N	Corporacin Lerma-Zedillo	FACT-0091	Material el+®ctrico	\N	\N	\N	{"id_operacion": "OP-00091", "fecha": "2026-09-18", "cliente": "Corporacin Lerma-Zedillo", "importe": 332087.38, "referencia": "FACT-0091", "descripcion": "Material el+®ctrico"}	2026-12-18 20:18:28.525381
330	4	FUENTE_A	OP-00092	FACT-0092	2026-11-28	81243.22	MXN	\N	\N	\N	Laboratorios Montalvo y Figueroa	FACT-0092	Herramientas el+®ctricas	\N	\N	\N	{"id_operacion": "OP-00092", "fecha": "2026-11-28", "cliente": "Laboratorios Montalvo y Figueroa", "importe": 81243.22, "referencia": "FACT-0092", "descripcion": "Herramientas el+®ctricas"}	2026-12-18 20:18:28.525381
331	4	FUENTE_A	OP-00093	FACT-0093	2026-10-11	346255.70	MXN	\N	\N	\N	Industrias S+íenz, Heredia y +üvalos	FACT-0093	Material el+®ctrico	\N	\N	\N	{"id_operacion": "OP-00093", "fecha": "2026-10-11", "cliente": "Industrias S+íenz, Heredia y +üvalos", "importe": 346255.7, "referencia": "FACT-0093", "descripcion": "Material el+®ctrico"}	2026-12-18 20:18:28.525381
332	4	FUENTE_A	OP-00094	FACT-0094	2026-11-05	88786.70	MXN	\N	\N	\N	Pi+¦a-Lebr+¦n	FACT-0094	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00094", "fecha": "2026-11-05", "cliente": "Pi+¦a-Lebr+¦n", "importe": 88786.7, "referencia": "FACT-0094", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
333	4	FUENTE_A	OP-00095	FACT-0095	2026-11-13	247452.96	MXN	\N	\N	\N	Acosta S.A. de C.V.	FACT-0095	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00095", "fecha": "2026-11-13", "cliente": "Acosta S.A. de C.V.", "importe": 247452.96, "referencia": "FACT-0095", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
334	4	FUENTE_A	OP-00096	FACT-0096	2026-12-08	424762.48	MXN	\N	\N	\N	Laboratorios Iglesias-Cuellar	FACT-0096	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00096", "fecha": "2026-12-08", "cliente": "Laboratorios Iglesias-Cuellar", "importe": 424762.48, "referencia": "FACT-0096", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
335	4	FUENTE_A	OP-00097	FACT-0097	2026-11-13	271727.58	MXN	\N	\N	\N	Ure+¦a y Ponce S. R.L. de C.V.	FACT-0097	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00097", "fecha": "2026-11-13", "cliente": "Ure+¦a y Ponce S. R.L. de C.V.", "importe": 271727.58, "referencia": "FACT-0097", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
336	4	FUENTE_A	OP-00098	FACT-0098	2026-09-21	133335.98	MXN	\N	\N	\N	Carrasco A.C.	FACT-0098	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00098", "fecha": "2026-09-21", "cliente": "Carrasco A.C.", "importe": 133335.98, "referencia": "FACT-0098", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
337	4	FUENTE_A	OP-00099	FACT-0099	2026-11-16	486532.27	MXN	\N	\N	\N	Industrias Aranda-Negr+¦n	FACT-0099	Material el+®ctrico	\N	\N	\N	{"id_operacion": "OP-00099", "fecha": "2026-11-16", "cliente": "Industrias Aranda-Negr+¦n", "importe": 486532.27, "referencia": "FACT-0099", "descripcion": "Material el+®ctrico"}	2026-12-18 20:18:28.525381
338	4	FUENTE_A	OP-00100	FACT-0100	2026-10-26	446131.23	MXN	\N	\N	\N	Club Cavazos-Arguello	FACT-0100	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00100", "fecha": "2026-10-26", "cliente": "Club Cavazos-Arguello", "importe": 446131.23, "referencia": "FACT-0100", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
339	4	FUENTE_A	OP-00101	FACT-0101	2026-11-19	397610.84	MXN	\N	\N	\N	Corporacin Arenas, Mu+¦iz y Gait+ín	FACT-0101	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00101", "fecha": "2026-11-19", "cliente": "Corporacin Arenas, Mu+¦iz y Gait+ín", "importe": 397610.84, "referencia": "FACT-0101", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
340	4	FUENTE_A	OP-00102	FACT-0102	2026-11-18	334793.11	MXN	\N	\N	\N	Laboratorios Candelaria y Moreno	FACT-0102	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00102", "fecha": "2026-11-18", "cliente": "Laboratorios Candelaria y Moreno", "importe": 334793.11, "referencia": "FACT-0102", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
341	4	FUENTE_A	OP-00103	FACT-0103	2026-10-08	115862.45	MXN	\N	\N	\N	Correa, Granado y Curiel	FACT-0103	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00103", "fecha": "2026-10-08", "cliente": "Correa, Granado y Curiel", "importe": 115862.45, "referencia": "FACT-0103", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
342	4	FUENTE_A	OP-00104	FACT-0104	2026-12-12	13133.67	MXN	\N	\N	\N	Club Alvarado-Duarte	FACT-0104	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00104", "fecha": "2026-12-12", "cliente": "Club Alvarado-Duarte", "importe": 13133.67, "referencia": "FACT-0104", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
343	4	FUENTE_A	OP-00105	FACT-0105	2026-11-29	497280.70	MXN	\N	\N	\N	Pati+¦o-Guzm+ín S.A. de C.V.	FACT-0105	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00105", "fecha": "2026-11-29", "cliente": "Pati+¦o-Guzm+ín S.A. de C.V.", "importe": 497280.7, "referencia": "FACT-0105", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
344	4	FUENTE_A	OP-00106	FACT-0106	2026-10-31	457517.33	MXN	\N	\N	\N	Proyectos Cardenas-Olivas	FACT-0106	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00106", "fecha": "2026-10-31", "cliente": "Proyectos Cardenas-Olivas", "importe": 457517.33, "referencia": "FACT-0106", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
345	4	FUENTE_A	OP-00107	FACT-0107	2026-11-09	464230.96	MXN	\N	\N	\N	Rodr+¡gez S.A.	FACT-0107	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00107", "fecha": "2026-11-09", "cliente": "Rodr+¡gez S.A.", "importe": 464230.96, "referencia": "FACT-0107", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
346	4	FUENTE_A	OP-00108	FACT-0108	2026-10-31	483360.75	MXN	\N	\N	\N	Proyectos Rinc+¦n y Montez	FACT-0108	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00108", "fecha": "2026-10-31", "cliente": "Proyectos Rinc+¦n y Montez", "importe": 483360.75, "referencia": "FACT-0108", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
347	4	FUENTE_A	OP-00109	FACT-0109	2026-10-17	426651.72	MXN	\N	\N	\N	Proyectos Gil, Garica y Alva	FACT-0109	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00109", "fecha": "2026-10-17", "cliente": "Proyectos Gil, Garica y Alva", "importe": 426651.72, "referencia": "FACT-0109", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
348	4	FUENTE_A	OP-00110	FACT-0110	2026-09-22	96264.60	MXN	\N	\N	\N	Club M+®ndez y Leiva	FACT-0110	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00110", "fecha": "2026-09-22", "cliente": "Club M+®ndez y Leiva", "importe": 96264.6, "referencia": "FACT-0110", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
349	4	FUENTE_A	OP-00111	FACT-0111	2026-10-10	85576.88	MXN	\N	\N	\N	Leiva-Montoya	FACT-0111	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00111", "fecha": "2026-10-10", "cliente": "Leiva-Montoya", "importe": 85576.88, "referencia": "FACT-0111", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
350	4	FUENTE_A	OP-00112	FACT-0112	2026-10-23	348318.87	MXN	\N	\N	\N	Ter+ín, Meraz y Amaya	FACT-0112	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00112", "fecha": "2026-10-23", "cliente": "Ter+ín, Meraz y Amaya", "importe": 348318.87, "referencia": "FACT-0112", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
351	4	FUENTE_A	OP-00113	FACT-0113	2026-11-22	105250.44	MXN	\N	\N	\N	Ibarra-Dom+¡nguez	FACT-0113	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00113", "fecha": "2026-11-22", "cliente": "Ibarra-Dom+¡nguez", "importe": 105250.44, "referencia": "FACT-0113", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
352	4	FUENTE_A	OP-00114	FACT-0114	2026-09-21	179964.74	MXN	\N	\N	\N	Despacho Cardona, Ybarra y Puente	FACT-0114	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00114", "fecha": "2026-09-21", "cliente": "Despacho Cardona, Ybarra y Puente", "importe": 179964.74, "referencia": "FACT-0114", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
353	4	FUENTE_A	OP-00115	FACT-0115	2026-11-19	148350.00	MXN	\N	\N	\N	Mart+¡nez-Pulido S. R.L. de C.V.	FACT-0115	Herramientas el+®ctricas	\N	\N	\N	{"id_operacion": "OP-00115", "fecha": "2026-11-19", "cliente": "Mart+¡nez-Pulido S. R.L. de C.V.", "importe": 148350.0, "referencia": "FACT-0115", "descripcion": "Herramientas el+®ctricas"}	2026-12-18 20:18:28.525381
354	4	FUENTE_A	OP-00116	FACT-0116	2026-11-29	424486.23	MXN	\N	\N	\N	Olmos-Vel+ízquez	FACT-0116	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00116", "fecha": "2026-11-29", "cliente": "Olmos-Vel+ízquez", "importe": 424486.23, "referencia": "FACT-0116", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
355	4	FUENTE_A	OP-00117	FACT-0117	2026-11-03	354746.59	MXN	\N	\N	\N	Corporacin Armend+íriz y Pulido	FACT-0117	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00117", "fecha": "2026-11-03", "cliente": "Corporacin Armend+íriz y Pulido", "importe": 354746.59, "referencia": "FACT-0117", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
356	4	FUENTE_A	OP-00118	FACT-0118	2026-11-04	404871.22	MXN	\N	\N	\N	Sol+¡s y Asociados	FACT-0118	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00118", "fecha": "2026-11-04", "cliente": "Sol+¡s y Asociados", "importe": 404871.22, "referencia": "FACT-0118", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
357	4	FUENTE_A	OP-00119	FACT-0119	2026-10-27	433669.09	MXN	\N	\N	\N	Corporacin Prado y Barrios	FACT-0119	Material el+®ctrico	\N	\N	\N	{"id_operacion": "OP-00119", "fecha": "2026-10-27", "cliente": "Corporacin Prado y Barrios", "importe": 433669.09, "referencia": "FACT-0119", "descripcion": "Material el+®ctrico"}	2026-12-18 20:18:28.525381
358	4	FUENTE_A	OP-00120	FACT-0120	2026-10-17	256159.86	MXN	\N	\N	\N	Mart+¡nez-Castellanos e Hijos	FACT-0120	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00120", "fecha": "2026-10-17", "cliente": "Mart+¡nez-Castellanos e Hijos", "importe": 256159.86, "referencia": "FACT-0120", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
359	4	FUENTE_A	OP-00121	FACT-0121	2026-11-10	399349.29	MXN	\N	\N	\N	Industrias Mares, Paredes y Mena	FACT-0121	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00121", "fecha": "2026-11-10", "cliente": "Industrias Mares, Paredes y Mena", "importe": 399349.29, "referencia": "FACT-0121", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
360	4	FUENTE_A	OP-00122	FACT-0122	2026-12-08	351281.47	MXN	\N	\N	\N	Lucero, Urrutia y Cavazos	FACT-0122	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00122", "fecha": "2026-12-08", "cliente": "Lucero, Urrutia y Cavazos", "importe": 351281.47, "referencia": "FACT-0122", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
361	4	FUENTE_A	OP-00123	FACT-0123	2026-10-01	443421.96	MXN	\N	\N	\N	Club Ojeda y Delgado	FACT-0123	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00123", "fecha": "2026-10-01", "cliente": "Club Ojeda y Delgado", "importe": 443421.96, "referencia": "FACT-0123", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
362	4	FUENTE_A	OP-00124	FACT-0124	2026-10-11	219798.59	MXN	\N	\N	\N	Club Ulibarri, Abrego y Maestas	FACT-0124	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00124", "fecha": "2026-10-11", "cliente": "Club Ulibarri, Abrego y Maestas", "importe": 219798.59, "referencia": "FACT-0124", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
363	4	FUENTE_A	OP-00125	FACT-0125	2026-09-21	164748.18	MXN	\N	\N	\N	Grupo Posada, Venegas y Zepeda	FACT-0125	Herramientas el+®ctricas	\N	\N	\N	{"id_operacion": "OP-00125", "fecha": "2026-09-21", "cliente": "Grupo Posada, Venegas y Zepeda", "importe": 164748.18, "referencia": "FACT-0125", "descripcion": "Herramientas el+®ctricas"}	2026-12-18 20:18:28.525381
364	4	FUENTE_A	OP-00126	FACT-0126	2026-10-14	490938.60	MXN	\N	\N	\N	Rivero-Quintanilla S.C.	FACT-0126	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00126", "fecha": "2026-10-14", "cliente": "Rivero-Quintanilla S.C.", "importe": 490938.6, "referencia": "FACT-0126", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
365	4	FUENTE_A	OP-00127	FACT-0127	2026-10-19	430341.90	MXN	\N	\N	\N	Industrias Rojas y de la O	FACT-0127	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00127", "fecha": "2026-10-19", "cliente": "Industrias Rojas y de la O", "importe": 430341.9, "referencia": "FACT-0127", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
366	4	FUENTE_A	OP-00128	FACT-0128	2026-10-25	20378.53	MXN	\N	\N	\N	Lim+¦n-Serrato	FACT-0128	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00128", "fecha": "2026-10-25", "cliente": "Lim+¦n-Serrato", "importe": 20378.53, "referencia": "FACT-0128", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
367	4	FUENTE_A	OP-00129	FACT-0129	2026-10-23	269004.13	MXN	\N	\N	\N	Cab+ín-Gollum e Hijos	FACT-0129	Material el+®ctrico	\N	\N	\N	{"id_operacion": "OP-00129", "fecha": "2026-10-23", "cliente": "Cab+ín-Gollum e Hijos", "importe": 269004.13, "referencia": "FACT-0129", "descripcion": "Material el+®ctrico"}	2026-12-18 20:18:28.525381
368	4	FUENTE_A	OP-00130	FACT-0130	2026-12-08	385226.78	MXN	\N	\N	\N	Grupo Far+¡as, Contreras y Alvarado	FACT-0130	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00130", "fecha": "2026-12-08", "cliente": "Grupo Far+¡as, Contreras y Alvarado", "importe": 385226.78, "referencia": "FACT-0130", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
369	4	FUENTE_A	OP-00131	FACT-0131	2026-12-11	229175.32	MXN	\N	\N	\N	Guevara S.C.	FACT-0131	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00131", "fecha": "2026-12-11", "cliente": "Guevara S.C.", "importe": 229175.32, "referencia": "FACT-0131", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
370	4	FUENTE_A	OP-00132	FACT-0132	2026-10-30	350056.59	MXN	\N	\N	\N	Res+®ndez-Pedroza	FACT-0132	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00132", "fecha": "2026-10-30", "cliente": "Res+®ndez-Pedroza", "importe": 350056.59, "referencia": "FACT-0132", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
371	4	FUENTE_A	OP-00133	FACT-0133	2026-11-30	487950.19	MXN	\N	\N	\N	Laboratorios Olivo y Salda+¦a	FACT-0133	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00133", "fecha": "2026-11-30", "cliente": "Laboratorios Olivo y Salda+¦a", "importe": 487950.19, "referencia": "FACT-0133", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
372	4	FUENTE_A	OP-00134	FACT-0134	2026-11-16	21492.69	MXN	\N	\N	\N	Guerrero, Cordero y Adame	FACT-0134	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00134", "fecha": "2026-11-16", "cliente": "Guerrero, Cordero y Adame", "importe": 21492.69, "referencia": "FACT-0134", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
373	4	FUENTE_A	OP-00135	FACT-0135	2026-11-27	220046.74	MXN	\N	\N	\N	Pizarro-Gaona	FACT-0135	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00135", "fecha": "2026-11-27", "cliente": "Pizarro-Gaona", "importe": 220046.74, "referencia": "FACT-0135", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
374	4	FUENTE_A	OP-00136	FACT-0136	2026-10-15	418154.08	MXN	\N	\N	\N	Proyectos Sisneros-Rivera	FACT-0136	Material de construcci+¦n	\N	\N	\N	{"id_operacion": "OP-00136", "fecha": "2026-10-15", "cliente": "Proyectos Sisneros-Rivera", "importe": 418154.08, "referencia": "FACT-0136", "descripcion": "Material de construcci+¦n"}	2026-12-18 20:18:28.525381
375	4	FUENTE_A	OP-00137	FACT-0137	2026-12-04	205067.52	MXN	\N	\N	\N	Vald+®s S.A.	FACT-0137	Herramientas el+®ctricas	\N	\N	\N	{"id_operacion": "OP-00137", "fecha": "2026-12-04", "cliente": "Vald+®s S.A.", "importe": 205067.52, "referencia": "FACT-0137", "descripcion": "Herramientas el+®ctricas"}	2026-12-18 20:18:28.525381
376	4	FUENTE_A	OP-00138	FACT-0138	2026-12-15	221733.76	MXN	\N	\N	\N	Reyes-Cepeda	FACT-0138	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00138", "fecha": "2026-12-15", "cliente": "Reyes-Cepeda", "importe": 221733.76, "referencia": "FACT-0138", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
377	4	FUENTE_A	OP-00139	FACT-0139	2026-10-29	92250.13	MXN	\N	\N	\N	Tamez y Valdivia S. R.L. de C.V.	FACT-0139	Material el+®ctrico	\N	\N	\N	{"id_operacion": "OP-00139", "fecha": "2026-10-29", "cliente": "Tamez y Valdivia S. R.L. de C.V.", "importe": 92250.13, "referencia": "FACT-0139", "descripcion": "Material el+®ctrico"}	2026-12-18 20:18:28.525381
378	4	FUENTE_A	OP-00140	FACT-0140	2026-12-15	477477.78	MXN	\N	\N	\N	Quintero-Santana S.C.	FACT-0140	Ferreter+¡a general	\N	\N	\N	{"id_operacion": "OP-00140", "fecha": "2026-12-15", "cliente": "Quintero-Santana S.C.", "importe": 477477.78, "referencia": "FACT-0140", "descripcion": "Ferreter+¡a general"}	2026-12-18 20:18:28.525381
379	4	FUENTE_A	OP-00141	FACT-0141	2026-10-13	277622.67	MXN	\N	\N	\N	Covarrubias y Rold+ín S.C.	FACT-0141	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00141", "fecha": "2026-10-13", "cliente": "Covarrubias y Rold+ín S.C.", "importe": 277622.67, "referencia": "FACT-0141", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
380	4	FUENTE_A	OP-00142	FACT-0142	2026-10-10	124617.76	MXN	\N	\N	\N	Proyectos Guti+®rrez, Lebr+¦n y Soliz	FACT-0142	Torniller+¡a y fijaciones	\N	\N	\N	{"id_operacion": "OP-00142", "fecha": "2026-10-10", "cliente": "Proyectos Guti+®rrez, Lebr+¦n y Soliz", "importe": 124617.76, "referencia": "FACT-0142", "descripcion": "Torniller+¡a y fijaciones"}	2026-12-18 20:18:28.525381
381	4	FUENTE_A	OP-00143	FACT-0143	2026-09-21	8182.35	MXN	\N	\N	\N	Griego y Laureano S.C.	FACT-0143	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00143", "fecha": "2026-09-21", "cliente": "Griego y Laureano S.C.", "importe": 8182.35, "referencia": "FACT-0143", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
382	4	FUENTE_A	OP-00144	FACT-0144	2026-10-08	47984.34	MXN	\N	\N	\N	Lira-Gollum	FACT-0144	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00144", "fecha": "2026-10-08", "cliente": "Lira-Gollum", "importe": 47984.34, "referencia": "FACT-0144", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
383	4	FUENTE_A	OP-00145	FACT-0145	2026-10-15	352125.27	MXN	\N	\N	\N	Corporacin Maya, Toledo y Blanco	FACT-0145	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00145", "fecha": "2026-10-15", "cliente": "Corporacin Maya, Toledo y Blanco", "importe": 352125.27, "referencia": "FACT-0145", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
384	4	FUENTE_A	OP-00146	FACT-0146	2026-11-30	49819.25	MXN	\N	\N	\N	Grupo Godoy-Olivera	FACT-0146	Material el+®ctrico	\N	\N	\N	{"id_operacion": "OP-00146", "fecha": "2026-11-30", "cliente": "Grupo Godoy-Olivera", "importe": 49819.25, "referencia": "FACT-0146", "descripcion": "Material el+®ctrico"}	2026-12-18 20:18:28.525381
385	4	FUENTE_A	OP-00147	FACT-0147	2026-11-07	173805.86	MXN	\N	\N	\N	Laboratorios Gallegos-Barela	FACT-0147	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00147", "fecha": "2026-11-07", "cliente": "Laboratorios Gallegos-Barela", "importe": 173805.86, "referencia": "FACT-0147", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
386	4	FUENTE_A	OP-00148	FACT-0148	2026-11-23	24981.40	MXN	\N	\N	\N	Pantoja, Men+®ndez y Torres	FACT-0148	Plomer+¡a	\N	\N	\N	{"id_operacion": "OP-00148", "fecha": "2026-11-23", "cliente": "Pantoja, Men+®ndez y Torres", "importe": 24981.4, "referencia": "FACT-0148", "descripcion": "Plomer+¡a"}	2026-12-18 20:18:28.525381
387	4	FUENTE_A	OP-00149	FACT-0149	2026-10-08	443453.51	MXN	\N	\N	\N	Pelayo y Ba+¦uelos S.A.	FACT-0149	Pinturas y acabados	\N	\N	\N	{"id_operacion": "OP-00149", "fecha": "2026-10-08", "cliente": "Pelayo y Ba+¦uelos S.A.", "importe": 443453.51, "referencia": "FACT-0149", "descripcion": "Pinturas y acabados"}	2026-12-18 20:18:28.525381
388	4	FUENTE_A	OP-00150	FACT-0150	2026-12-06	313304.10	MXN	\N	\N	\N	Ord+¦+¦ez, Viera y Almonte	FACT-0150	Herramientas el+®ctricas	\N	\N	\N	{"id_operacion": "OP-00150", "fecha": "2026-12-06", "cliente": "Ord+¦+¦ez, Viera y Almonte", "importe": 313304.1, "referencia": "FACT-0150", "descripcion": "Herramientas el+®ctricas"}	2026-12-18 20:18:28.525381
389	5	FUENTE_B	PAG-00001	FACT-0001	2026-10-25	475406.44	MXN	\N	\N	\N	\N	FACT-0001	PAGO FACTURA 0001	BBVA	ABONO	\N	{"id_pago": "PAG-00001", "fecha_pago": "2026-10-25", "banco": "BBVA", "importe_pagado": 475406.44, "referencia_pago": "FACT-0001", "concepto": "PAGO FACTURA 0001", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
390	5	FUENTE_B	PAG-00002	FACT-0002	2026-10-05	299730.58	MXN	\N	\N	\N	\N	FACT-0002	PAGO FACTURA 0002	HSBC	ABONO	\N	{"id_pago": "PAG-00002", "fecha_pago": "2026-10-05", "banco": "HSBC", "importe_pagado": 299730.58, "referencia_pago": "FACT-0002", "concepto": "PAGO FACTURA 0002", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
391	5	FUENTE_B	PAG-00003	FACT-0003	2026-09-24	50887.48	MXN	\N	\N	\N	\N	FACT-0003	PAGO FACTURA 0003	HSBC	ABONO	\N	{"id_pago": "PAG-00003", "fecha_pago": "2026-09-24", "banco": "HSBC", "importe_pagado": 50887.48, "referencia_pago": "FACT-0003", "concepto": "PAGO FACTURA 0003", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
392	5	FUENTE_B	PAG-00004	FACT-0004	2026-09-19	167520.60	MXN	\N	\N	\N	\N	FACT-0004	PAGO FACTURA 0004	Banamex	ABONO	\N	{"id_pago": "PAG-00004", "fecha_pago": "2026-09-19", "banco": "Banamex", "importe_pagado": 167520.6, "referencia_pago": "FACT-0004", "concepto": "PAGO FACTURA 0004", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
393	5	FUENTE_B	PAG-00005	FACT-0005	2026-11-24	29149.38	MXN	\N	\N	\N	\N	FACT-0005	PAGO FACTURA 0005	Banorte	ABONO	\N	{"id_pago": "PAG-00005", "fecha_pago": "2026-11-24", "banco": "Banorte", "importe_pagado": 29149.38, "referencia_pago": "FACT-0005", "concepto": "PAGO FACTURA 0005", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
394	5	FUENTE_B	PAG-00006	FACT-0006	2026-11-16	106957.22	MXN	\N	\N	\N	\N	FACT-0006	PAGO FACTURA 0006	BBVA	ABONO	\N	{"id_pago": "PAG-00006", "fecha_pago": "2026-11-16", "banco": "BBVA", "importe_pagado": 106957.22, "referencia_pago": "FACT-0006", "concepto": "PAGO FACTURA 0006", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
395	5	FUENTE_B	PAG-00007	FACT-0007	2026-11-25	309123.27	MXN	\N	\N	\N	\N	FACT-0007	PAGO FACTURA 0007	Banamex	ABONO	\N	{"id_pago": "PAG-00007", "fecha_pago": "2026-11-25", "banco": "Banamex", "importe_pagado": 309123.27, "referencia_pago": "FACT-0007", "concepto": "PAGO FACTURA 0007", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
396	5	FUENTE_B	PAG-00008	FACT-0008	2026-11-24	4526.09	MXN	\N	\N	\N	\N	FACT-0008	PAGO FACTURA 0008	Santander	ABONO	\N	{"id_pago": "PAG-00008", "fecha_pago": "2026-11-24", "banco": "Santander", "importe_pagado": 4526.09, "referencia_pago": "FACT-0008", "concepto": "PAGO FACTURA 0008", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
397	5	FUENTE_B	PAG-00009	FACT-0009	2026-10-28	262862.56	MXN	\N	\N	\N	\N	FACT-0009	PAGO FACTURA 0009	Banamex	ABONO	\N	{"id_pago": "PAG-00009", "fecha_pago": "2026-10-28", "banco": "Banamex", "importe_pagado": 262862.56, "referencia_pago": "FACT-0009", "concepto": "PAGO FACTURA 0009", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
398	5	FUENTE_B	PAG-00010	FACT-0010	2026-11-04	24286.17	MXN	\N	\N	\N	\N	FACT-0010	PAGO FACTURA 0010	Banamex	ABONO	\N	{"id_pago": "PAG-00010", "fecha_pago": "2026-11-04", "banco": "Banamex", "importe_pagado": 24286.17, "referencia_pago": "FACT-0010", "concepto": "PAGO FACTURA 0010", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
399	5	FUENTE_B	PAG-00011	FACT-0011	2026-09-27	117152.90	MXN	\N	\N	\N	\N	FACT-0011	PAGO FACTURA 0011	Banorte	ABONO	\N	{"id_pago": "PAG-00011", "fecha_pago": "2026-09-27", "banco": "Banorte", "importe_pagado": 117152.9, "referencia_pago": "FACT-0011", "concepto": "PAGO FACTURA 0011", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
400	5	FUENTE_B	PAG-00012	FACT-0012	2026-10-30	309574.62	MXN	\N	\N	\N	\N	FACT-0012	PAGO FACTURA 0012	Santander	ABONO	\N	{"id_pago": "PAG-00012", "fecha_pago": "2026-10-30", "banco": "Santander", "importe_pagado": 309574.62, "referencia_pago": "FACT-0012", "concepto": "PAGO FACTURA 0012", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
401	5	FUENTE_B	PAG-00013	FACT-0013	2026-10-22	491632.21	MXN	\N	\N	\N	\N	FACT-0013	PAGO FACTURA 0013	Banamex	ABONO	\N	{"id_pago": "PAG-00013", "fecha_pago": "2026-10-22", "banco": "Banamex", "importe_pagado": 491632.21, "referencia_pago": "FACT-0013", "concepto": "PAGO FACTURA 0013", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
402	5	FUENTE_B	PAG-00014	FACT-0014	2026-12-13	430110.26	MXN	\N	\N	\N	\N	FACT-0014	PAGO FACTURA 0014	BBVA	ABONO	\N	{"id_pago": "PAG-00014", "fecha_pago": "2026-12-13", "banco": "BBVA", "importe_pagado": 430110.26, "referencia_pago": "FACT-0014", "concepto": "PAGO FACTURA 0014", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
403	5	FUENTE_B	PAG-00015	FACT-0015	2026-11-25	225799.13	MXN	\N	\N	\N	\N	FACT-0015	PAGO FACTURA 0015	BBVA	ABONO	\N	{"id_pago": "PAG-00015", "fecha_pago": "2026-11-25", "banco": "BBVA", "importe_pagado": 225799.13, "referencia_pago": "FACT-0015", "concepto": "PAGO FACTURA 0015", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
404	5	FUENTE_B	PAG-00016	FACT-0016	2026-12-12	471158.68	MXN	\N	\N	\N	\N	FACT-0016	PAGO FACTURA 0016	HSBC	ABONO	\N	{"id_pago": "PAG-00016", "fecha_pago": "2026-12-12", "banco": "HSBC", "importe_pagado": 471158.68, "referencia_pago": "FACT-0016", "concepto": "PAGO FACTURA 0016", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
405	5	FUENTE_B	PAG-00017	FACT-0017	2026-12-07	8967.16	MXN	\N	\N	\N	\N	FACT-0017	PAGO FACTURA 0017	Santander	ABONO	\N	{"id_pago": "PAG-00017", "fecha_pago": "2026-12-07", "banco": "Santander", "importe_pagado": 8967.16, "referencia_pago": "FACT-0017", "concepto": "PAGO FACTURA 0017", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
406	5	FUENTE_B	PAG-00018	FACT-0018	2026-09-23	121271.71	MXN	\N	\N	\N	\N	FACT-0018	PAGO FACTURA 0018	Santander	ABONO	\N	{"id_pago": "PAG-00018", "fecha_pago": "2026-09-23", "banco": "Santander", "importe_pagado": 121271.71, "referencia_pago": "FACT-0018", "concepto": "PAGO FACTURA 0018", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
407	5	FUENTE_B	PAG-00019	FACT-0019	2026-10-06	305388.33	MXN	\N	\N	\N	\N	FACT-0019	PAGO FACTURA 0019	HSBC	ABONO	\N	{"id_pago": "PAG-00019", "fecha_pago": "2026-10-06", "banco": "HSBC", "importe_pagado": 305388.33, "referencia_pago": "FACT-0019", "concepto": "PAGO FACTURA 0019", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
408	5	FUENTE_B	PAG-00020	FACT-0020	2026-11-11	454750.88	MXN	\N	\N	\N	\N	FACT-0020	PAGO FACTURA 0020	Banamex	ABONO	\N	{"id_pago": "PAG-00020", "fecha_pago": "2026-11-11", "banco": "Banamex", "importe_pagado": 454750.88, "referencia_pago": "FACT-0020", "concepto": "PAGO FACTURA 0020", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
409	5	FUENTE_B	PAG-00021	FACT-0021	2026-10-27	331598.62	MXN	\N	\N	\N	\N	FACT-0021	PAGO FACTURA 0021	Santander	ABONO	\N	{"id_pago": "PAG-00021", "fecha_pago": "2026-10-27", "banco": "Santander", "importe_pagado": 331598.62, "referencia_pago": "FACT-0021", "concepto": "PAGO FACTURA 0021", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
410	5	FUENTE_B	PAG-00022	FACT-0022	2026-12-10	104762.89	MXN	\N	\N	\N	\N	FACT-0022	PAGO FACTURA 0022	BBVA	ABONO	\N	{"id_pago": "PAG-00022", "fecha_pago": "2026-12-10", "banco": "BBVA", "importe_pagado": 104762.89, "referencia_pago": "FACT-0022", "concepto": "PAGO FACTURA 0022", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
411	5	FUENTE_B	PAG-00023	FACT-0023	2026-10-23	16625.33	MXN	\N	\N	\N	\N	FACT-0023	PAGO FACTURA 0023	BBVA	ABONO	\N	{"id_pago": "PAG-00023", "fecha_pago": "2026-10-23", "banco": "BBVA", "importe_pagado": 16625.33, "referencia_pago": "FACT-0023", "concepto": "PAGO FACTURA 0023", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
412	5	FUENTE_B	PAG-00024	FACT-0024	2026-11-02	469809.97	MXN	\N	\N	\N	\N	FACT-0024	PAGO FACTURA 0024	Banorte	ABONO	\N	{"id_pago": "PAG-00024", "fecha_pago": "2026-11-02", "banco": "Banorte", "importe_pagado": 469809.97, "referencia_pago": "FACT-0024", "concepto": "PAGO FACTURA 0024", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
413	5	FUENTE_B	PAG-00025	FACT-0025	2026-12-02	363908.73	MXN	\N	\N	\N	\N	FACT-0025	PAGO FACTURA 0025	Santander	ABONO	\N	{"id_pago": "PAG-00025", "fecha_pago": "2026-12-02", "banco": "Santander", "importe_pagado": 363908.73, "referencia_pago": "FACT-0025", "concepto": "PAGO FACTURA 0025", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
414	5	FUENTE_B	PAG-00026	FACT-0026	2026-10-05	285651.54	MXN	\N	\N	\N	\N	FACT-0026	PAGO FACTURA 0026	Banamex	ABONO	\N	{"id_pago": "PAG-00026", "fecha_pago": "2026-10-05", "banco": "Banamex", "importe_pagado": 285651.54, "referencia_pago": "FACT-0026", "concepto": "PAGO FACTURA 0026", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
415	5	FUENTE_B	PAG-00027	FACT-0027	2026-10-15	163339.84	MXN	\N	\N	\N	\N	FACT-0027	PAGO FACTURA 0027	HSBC	ABONO	\N	{"id_pago": "PAG-00027", "fecha_pago": "2026-10-15", "banco": "HSBC", "importe_pagado": 163339.84, "referencia_pago": "FACT-0027", "concepto": "PAGO FACTURA 0027", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
416	5	FUENTE_B	PAG-00028	FACT-0028	2026-09-25	270306.37	MXN	\N	\N	\N	\N	FACT-0028	PAGO FACTURA 0028	HSBC	ABONO	\N	{"id_pago": "PAG-00028", "fecha_pago": "2026-09-25", "banco": "HSBC", "importe_pagado": 270306.37, "referencia_pago": "FACT-0028", "concepto": "PAGO FACTURA 0028", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
417	5	FUENTE_B	PAG-00029	FACT-0029	2026-09-18	141186.32	MXN	\N	\N	\N	\N	FACT-0029	PAGO FACTURA 0029	Banamex	ABONO	\N	{"id_pago": "PAG-00029", "fecha_pago": "2026-09-18", "banco": "Banamex", "importe_pagado": 141186.32, "referencia_pago": "FACT-0029", "concepto": "PAGO FACTURA 0029", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
418	5	FUENTE_B	PAG-00030	FACT-0030	2026-11-05	148840.48	MXN	\N	\N	\N	\N	FACT-0030	PAGO FACTURA 0030	Banorte	ABONO	\N	{"id_pago": "PAG-00030", "fecha_pago": "2026-11-05", "banco": "Banorte", "importe_pagado": 148840.48, "referencia_pago": "FACT-0030", "concepto": "PAGO FACTURA 0030", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
419	5	FUENTE_B	PAG-00031	FACT-0031	2026-10-12	8802.57	MXN	\N	\N	\N	\N	FACT-0031	PAGO FACTURA 0031	HSBC	ABONO	\N	{"id_pago": "PAG-00031", "fecha_pago": "2026-10-12", "banco": "HSBC", "importe_pagado": 8802.57, "referencia_pago": "FACT-0031", "concepto": "PAGO FACTURA 0031", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
420	5	FUENTE_B	PAG-00032	FACT-0032	2026-09-19	198045.88	MXN	\N	\N	\N	\N	FACT-0032	PAGO FACTURA 0032	Santander	ABONO	\N	{"id_pago": "PAG-00032", "fecha_pago": "2026-09-19", "banco": "Santander", "importe_pagado": 198045.88, "referencia_pago": "FACT-0032", "concepto": "PAGO FACTURA 0032", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
421	5	FUENTE_B	PAG-00033	FACT-0033	2026-12-05	100222.36	MXN	\N	\N	\N	\N	FACT-0033	PAGO FACTURA 0033	Banorte	ABONO	\N	{"id_pago": "PAG-00033", "fecha_pago": "2026-12-05", "banco": "Banorte", "importe_pagado": 100222.36, "referencia_pago": "FACT-0033", "concepto": "PAGO FACTURA 0033", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
422	5	FUENTE_B	PAG-00034	FACT-0034	2026-11-11	385863.90	MXN	\N	\N	\N	\N	FACT-0034	PAGO FACTURA 0034	Santander	ABONO	\N	{"id_pago": "PAG-00034", "fecha_pago": "2026-11-11", "banco": "Santander", "importe_pagado": 385863.9, "referencia_pago": "FACT-0034", "concepto": "PAGO FACTURA 0034", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
423	5	FUENTE_B	PAG-00035	FACT-0035	2026-11-05	457564.88	MXN	\N	\N	\N	\N	FACT-0035	PAGO FACTURA 0035	BBVA	ABONO	\N	{"id_pago": "PAG-00035", "fecha_pago": "2026-11-05", "banco": "BBVA", "importe_pagado": 457564.88, "referencia_pago": "FACT-0035", "concepto": "PAGO FACTURA 0035", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
424	5	FUENTE_B	PAG-00036	FACT-0036	2026-10-05	225275.89	MXN	\N	\N	\N	\N	FACT-0036	PAGO FACTURA 0036	Banorte	ABONO	\N	{"id_pago": "PAG-00036", "fecha_pago": "2026-10-05", "banco": "Banorte", "importe_pagado": 225275.89, "referencia_pago": "FACT-0036", "concepto": "PAGO FACTURA 0036", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
425	5	FUENTE_B	PAG-00037	FACT-0037	2026-10-29	186038.31	MXN	\N	\N	\N	\N	FACT-0037	PAGO FACTURA 0037	HSBC	ABONO	\N	{"id_pago": "PAG-00037", "fecha_pago": "2026-10-29", "banco": "HSBC", "importe_pagado": 186038.31, "referencia_pago": "FACT-0037", "concepto": "PAGO FACTURA 0037", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
426	5	FUENTE_B	PAG-00038	FACT-0038	2026-09-19	333295.26	MXN	\N	\N	\N	\N	FACT-0038	PAGO FACTURA 0038	Banorte	ABONO	\N	{"id_pago": "PAG-00038", "fecha_pago": "2026-09-19", "banco": "Banorte", "importe_pagado": 333295.26, "referencia_pago": "FACT-0038", "concepto": "PAGO FACTURA 0038", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
427	5	FUENTE_B	PAG-00039	FACT-0039	2026-09-21	443719.16	MXN	\N	\N	\N	\N	FACT-0039	PAGO FACTURA 0039	Banorte	ABONO	\N	{"id_pago": "PAG-00039", "fecha_pago": "2026-09-21", "banco": "Banorte", "importe_pagado": 443719.16, "referencia_pago": "FACT-0039", "concepto": "PAGO FACTURA 0039", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
428	5	FUENTE_B	PAG-00040	FACT-0040	2026-10-30	356909.15	MXN	\N	\N	\N	\N	FACT-0040	PAGO FACTURA 0040	Banorte	ABONO	\N	{"id_pago": "PAG-00040", "fecha_pago": "2026-10-30", "banco": "Banorte", "importe_pagado": 356909.15, "referencia_pago": "FACT-0040", "concepto": "PAGO FACTURA 0040", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
429	5	FUENTE_B	PAG-00041	FACT-9040	2026-11-12	59961.68	MXN	\N	\N	\N	\N	FACT-9040	TRANSFERENCIA RECIBIDA	Santander	ABONO	\N	{"id_pago": "PAG-00041", "fecha_pago": "2026-11-12", "banco": "Santander", "importe_pagado": 59961.68, "referencia_pago": "FACT-9040", "concepto": "TRANSFERENCIA RECIBIDA", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
430	5	FUENTE_B	PAG-00042	FACT-9041	2026-10-09	140863.75	MXN	\N	\N	\N	\N	FACT-9041	TRANSFERENCIA RECIBIDA	Banorte	ABONO	\N	{"id_pago": "PAG-00042", "fecha_pago": "2026-10-09", "banco": "Banorte", "importe_pagado": 140863.75, "referencia_pago": "FACT-9041", "concepto": "TRANSFERENCIA RECIBIDA", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
431	5	FUENTE_B	PAG-00043	FACT-9042	2026-10-02	12641.33	MXN	\N	\N	\N	\N	FACT-9042	TRANSFERENCIA RECIBIDA	HSBC	ABONO	\N	{"id_pago": "PAG-00043", "fecha_pago": "2026-10-02", "banco": "HSBC", "importe_pagado": 12641.33, "referencia_pago": "FACT-9042", "concepto": "TRANSFERENCIA RECIBIDA", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
432	5	FUENTE_B	PAG-00044	FACT-9043	2026-09-18	193678.21	MXN	\N	\N	\N	\N	FACT-9043	TRANSFERENCIA RECIBIDA	HSBC	ABONO	\N	{"id_pago": "PAG-00044", "fecha_pago": "2026-09-18", "banco": "HSBC", "importe_pagado": 193678.21, "referencia_pago": "FACT-9043", "concepto": "TRANSFERENCIA RECIBIDA", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
433	5	FUENTE_B	PAG-00045	FACT-9044	2026-11-10	87576.83	MXN	\N	\N	\N	\N	FACT-9044	TRANSFERENCIA RECIBIDA	Banorte	ABONO	\N	{"id_pago": "PAG-00045", "fecha_pago": "2026-11-10", "banco": "Banorte", "importe_pagado": 87576.83, "referencia_pago": "FACT-9044", "concepto": "TRANSFERENCIA RECIBIDA", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
434	5	FUENTE_B	PAG-00046	FACT-9045	2026-11-22	198148.50	MXN	\N	\N	\N	\N	FACT-9045	TRANSFERENCIA RECIBIDA	Santander	ABONO	\N	{"id_pago": "PAG-00046", "fecha_pago": "2026-11-22", "banco": "Santander", "importe_pagado": 198148.5, "referencia_pago": "FACT-9045", "concepto": "TRANSFERENCIA RECIBIDA", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
435	5	FUENTE_B	PAG-00047	FACT-9046	2026-11-10	53753.21	MXN	\N	\N	\N	\N	FACT-9046	TRANSFERENCIA RECIBIDA	Banorte	ABONO	\N	{"id_pago": "PAG-00047", "fecha_pago": "2026-11-10", "banco": "Banorte", "importe_pagado": 53753.21, "referencia_pago": "FACT-9046", "concepto": "TRANSFERENCIA RECIBIDA", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
436	5	FUENTE_B	PAG-00048	FACT-9047	2026-11-22	51526.39	MXN	\N	\N	\N	\N	FACT-9047	TRANSFERENCIA RECIBIDA	HSBC	ABONO	\N	{"id_pago": "PAG-00048", "fecha_pago": "2026-11-22", "banco": "HSBC", "importe_pagado": 51526.39, "referencia_pago": "FACT-9047", "concepto": "TRANSFERENCIA RECIBIDA", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
437	5	FUENTE_B	PAG-00049	FACT-9048	2026-10-22	149282.21	MXN	\N	\N	\N	\N	FACT-9048	TRANSFERENCIA RECIBIDA	HSBC	ABONO	\N	{"id_pago": "PAG-00049", "fecha_pago": "2026-10-22", "banco": "HSBC", "importe_pagado": 149282.21, "referencia_pago": "FACT-9048", "concepto": "TRANSFERENCIA RECIBIDA", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
438	5	FUENTE_B	PAG-00050	FACT-9049	2026-11-16	109193.86	MXN	\N	\N	\N	\N	FACT-9049	TRANSFERENCIA RECIBIDA	BBVA	ABONO	\N	{"id_pago": "PAG-00050", "fecha_pago": "2026-11-16", "banco": "BBVA", "importe_pagado": 109193.86, "referencia_pago": "FACT-9049", "concepto": "TRANSFERENCIA RECIBIDA", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
439	5	FUENTE_B	PAG-00051	FACT-9050	2026-09-23	67409.67	MXN	\N	\N	\N	\N	FACT-9050	TRANSFERENCIA RECIBIDA	BBVA	ABONO	\N	{"id_pago": "PAG-00051", "fecha_pago": "2026-09-23", "banco": "BBVA", "importe_pagado": 67409.67, "referencia_pago": "FACT-9050", "concepto": "TRANSFERENCIA RECIBIDA", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
440	5	FUENTE_B	PAG-00052	FACT-9051	2026-10-18	80894.33	MXN	\N	\N	\N	\N	FACT-9051	TRANSFERENCIA RECIBIDA	Santander	ABONO	\N	{"id_pago": "PAG-00052", "fecha_pago": "2026-10-18", "banco": "Santander", "importe_pagado": 80894.33, "referencia_pago": "FACT-9051", "concepto": "TRANSFERENCIA RECIBIDA", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
441	5	FUENTE_B	PAG-00053	FACT-9052	2026-12-04	181549.49	MXN	\N	\N	\N	\N	FACT-9052	TRANSFERENCIA RECIBIDA	HSBC	ABONO	\N	{"id_pago": "PAG-00053", "fecha_pago": "2026-12-04", "banco": "HSBC", "importe_pagado": 181549.49, "referencia_pago": "FACT-9052", "concepto": "TRANSFERENCIA RECIBIDA", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
442	5	FUENTE_B	PAG-00054	FACT-9053	2026-10-01	67266.16	MXN	\N	\N	\N	\N	FACT-9053	TRANSFERENCIA RECIBIDA	BBVA	ABONO	\N	{"id_pago": "PAG-00054", "fecha_pago": "2026-10-01", "banco": "BBVA", "importe_pagado": 67266.16, "referencia_pago": "FACT-9053", "concepto": "TRANSFERENCIA RECIBIDA", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
443	5	FUENTE_B	PAG-00055	FACT-9054	2026-09-29	116820.39	MXN	\N	\N	\N	\N	FACT-9054	TRANSFERENCIA RECIBIDA	Banamex	ABONO	\N	{"id_pago": "PAG-00055", "fecha_pago": "2026-09-29", "banco": "Banamex", "importe_pagado": 116820.39, "referencia_pago": "FACT-9054", "concepto": "TRANSFERENCIA RECIBIDA", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
444	5	FUENTE_B	PAG-00056	FACT-0041	2026-12-11	281077.32	MXN	\N	\N	\N	\N	FACT-0041	PAGO DUPLICADO 0041	HSBC	ABONO	\N	{"id_pago": "PAG-00056", "fecha_pago": "2026-12-11", "banco": "HSBC", "importe_pagado": 281077.32, "referencia_pago": "FACT-0041", "concepto": "PAGO DUPLICADO 0041", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
445	5	FUENTE_B	PAG-00057	FACT-0041	2026-12-12	281077.32	MXN	\N	\N	\N	\N	FACT-0041	PAGO DUPLICADO 0041	HSBC	ABONO	\N	{"id_pago": "PAG-00057", "fecha_pago": "2026-12-12", "banco": "HSBC", "importe_pagado": 281077.32, "referencia_pago": "FACT-0041", "concepto": "PAGO DUPLICADO 0041", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
446	5	FUENTE_B	PAG-00058	FACT-0042	2026-12-02	247404.00	MXN	\N	\N	\N	\N	FACT-0042	PAGO DUPLICADO 0042	Santander	ABONO	\N	{"id_pago": "PAG-00058", "fecha_pago": "2026-12-02", "banco": "Santander", "importe_pagado": 247404.0, "referencia_pago": "FACT-0042", "concepto": "PAGO DUPLICADO 0042", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
447	5	FUENTE_B	PAG-00059	FACT-0042	2026-12-03	247404.00	MXN	\N	\N	\N	\N	FACT-0042	PAGO DUPLICADO 0042	Banamex	ABONO	\N	{"id_pago": "PAG-00059", "fecha_pago": "2026-12-03", "banco": "Banamex", "importe_pagado": 247404.0, "referencia_pago": "FACT-0042", "concepto": "PAGO DUPLICADO 0042", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
448	5	FUENTE_B	PAG-00060	FACT-0043	2026-09-28	214342.97	MXN	\N	\N	\N	\N	FACT-0043	PAGO DUPLICADO 0043	BBVA	ABONO	\N	{"id_pago": "PAG-00060", "fecha_pago": "2026-09-28", "banco": "BBVA", "importe_pagado": 214342.97, "referencia_pago": "FACT-0043", "concepto": "PAGO DUPLICADO 0043", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
449	5	FUENTE_B	PAG-00061	FACT-0043	2026-09-29	214342.97	MXN	\N	\N	\N	\N	FACT-0043	PAGO DUPLICADO 0043	Banamex	ABONO	\N	{"id_pago": "PAG-00061", "fecha_pago": "2026-09-29", "banco": "Banamex", "importe_pagado": 214342.97, "referencia_pago": "FACT-0043", "concepto": "PAGO DUPLICADO 0043", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
450	5	FUENTE_B	PAG-00062	FACT-0044	2026-09-30	101657.88	MXN	\N	\N	\N	\N	FACT-0044	PAGO DUPLICADO 0044	Santander	ABONO	\N	{"id_pago": "PAG-00062", "fecha_pago": "2026-09-30", "banco": "Santander", "importe_pagado": 101657.88, "referencia_pago": "FACT-0044", "concepto": "PAGO DUPLICADO 0044", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
451	5	FUENTE_B	PAG-00063	FACT-0044	2026-10-01	101657.88	MXN	\N	\N	\N	\N	FACT-0044	PAGO DUPLICADO 0044	HSBC	ABONO	\N	{"id_pago": "PAG-00063", "fecha_pago": "2026-10-01", "banco": "HSBC", "importe_pagado": 101657.88, "referencia_pago": "FACT-0044", "concepto": "PAGO DUPLICADO 0044", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
452	5	FUENTE_B	PAG-00064	FACT-0045	2026-10-25	282074.51	MXN	\N	\N	\N	\N	FACT-0045	PAGO DUPLICADO 0045	Banamex	ABONO	\N	{"id_pago": "PAG-00064", "fecha_pago": "2026-10-25", "banco": "Banamex", "importe_pagado": 282074.51, "referencia_pago": "FACT-0045", "concepto": "PAGO DUPLICADO 0045", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
453	5	FUENTE_B	PAG-00065	FACT-0045	2026-10-26	282074.51	MXN	\N	\N	\N	\N	FACT-0045	PAGO DUPLICADO 0045	HSBC	ABONO	\N	{"id_pago": "PAG-00065", "fecha_pago": "2026-10-26", "banco": "HSBC", "importe_pagado": 282074.51, "referencia_pago": "FACT-0045", "concepto": "PAGO DUPLICADO 0045", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
454	5	FUENTE_B	PAG-00066	FACT-0046	2026-11-23	263520.54	MXN	\N	\N	\N	\N	FACT-0046	PAGO CON DIFERENCIA 0046	HSBC	ABONO	\N	{"id_pago": "PAG-00066", "fecha_pago": "2026-11-23", "banco": "HSBC", "importe_pagado": 263520.54, "referencia_pago": "FACT-0046", "concepto": "PAGO CON DIFERENCIA 0046", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
455	5	FUENTE_B	PAG-00067	FACT-0047	2026-11-03	116969.90	MXN	\N	\N	\N	\N	FACT-0047	PAGO CON DIFERENCIA 0047	Banorte	ABONO	\N	{"id_pago": "PAG-00067", "fecha_pago": "2026-11-03", "banco": "Banorte", "importe_pagado": 116969.9, "referencia_pago": "FACT-0047", "concepto": "PAGO CON DIFERENCIA 0047", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
456	5	FUENTE_B	PAG-00068	FACT-0048	2026-11-14	271603.60	MXN	\N	\N	\N	\N	FACT-0048	PAGO CON DIFERENCIA 0048	HSBC	ABONO	\N	{"id_pago": "PAG-00068", "fecha_pago": "2026-11-14", "banco": "HSBC", "importe_pagado": 271603.6, "referencia_pago": "FACT-0048", "concepto": "PAGO CON DIFERENCIA 0048", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
457	5	FUENTE_B	PAG-00069	FACT-0049	2026-09-21	477823.79	MXN	\N	\N	\N	\N	FACT-0049	PAGO CON DIFERENCIA 0049	Banamex	ABONO	\N	{"id_pago": "PAG-00069", "fecha_pago": "2026-09-21", "banco": "Banamex", "importe_pagado": 477823.79, "referencia_pago": "FACT-0049", "concepto": "PAGO CON DIFERENCIA 0049", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
458	5	FUENTE_B	PAG-00070	FACT-0050	2026-11-01	166165.98	MXN	\N	\N	\N	\N	FACT-0050	PAGO CON DIFERENCIA 0050	Banamex	ABONO	\N	{"id_pago": "PAG-00070", "fecha_pago": "2026-11-01", "banco": "Banamex", "importe_pagado": 166165.98, "referencia_pago": "FACT-0050", "concepto": "PAGO CON DIFERENCIA 0050", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
459	5	FUENTE_B	PAG-00071	FACT-0051	2026-12-10	260086.18	MXN	\N	\N	\N	\N	FACT-0051	PAGO CON DIFERENCIA 0051	HSBC	ABONO	\N	{"id_pago": "PAG-00071", "fecha_pago": "2026-12-10", "banco": "HSBC", "importe_pagado": 260086.18, "referencia_pago": "FACT-0051", "concepto": "PAGO CON DIFERENCIA 0051", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
460	5	FUENTE_B	PAG-00072	FACT-0052	2026-11-02	193748.29	MXN	\N	\N	\N	\N	FACT-0052	PAGO CON DIFERENCIA 0052	Banorte	ABONO	\N	{"id_pago": "PAG-00072", "fecha_pago": "2026-11-02", "banco": "Banorte", "importe_pagado": 193748.29, "referencia_pago": "FACT-0052", "concepto": "PAGO CON DIFERENCIA 0052", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
461	5	FUENTE_B	PAG-00073	FACT-0053	2026-10-02	185514.96	MXN	\N	\N	\N	\N	FACT-0053	PAGO CON DIFERENCIA 0053	HSBC	ABONO	\N	{"id_pago": "PAG-00073", "fecha_pago": "2026-10-02", "banco": "HSBC", "importe_pagado": 185514.96, "referencia_pago": "FACT-0053", "concepto": "PAGO CON DIFERENCIA 0053", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
462	5	FUENTE_B	PAG-00074	FACT-0054	2026-09-18	175864.90	MXN	\N	\N	\N	\N	FACT-0054	PAGO CON DIFERENCIA 0054	Santander	ABONO	\N	{"id_pago": "PAG-00074", "fecha_pago": "2026-09-18", "banco": "Santander", "importe_pagado": 175864.9, "referencia_pago": "FACT-0054", "concepto": "PAGO CON DIFERENCIA 0054", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
463	5	FUENTE_B	PAG-00075	FACT-0055	2026-12-15	102332.79	MXN	\N	\N	\N	\N	FACT-0055	PAGO CON DIFERENCIA 0055	BBVA	ABONO	\N	{"id_pago": "PAG-00075", "fecha_pago": "2026-12-15", "banco": "BBVA", "importe_pagado": 102332.79, "referencia_pago": "FACT-0055", "concepto": "PAGO CON DIFERENCIA 0055", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
464	5	FUENTE_B	PAG-00076	FACT-0056	2026-10-08	430504.56	MXN	\N	\N	\N	\N	FACT-0056	PAGO FECHA DISTINTA 0056	BBVA	ABONO	\N	{"id_pago": "PAG-00076", "fecha_pago": "2026-10-08", "banco": "BBVA", "importe_pagado": 430504.56, "referencia_pago": "FACT-0056", "concepto": "PAGO FECHA DISTINTA 0056", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
465	5	FUENTE_B	PAG-00077	FACT-0057	2026-09-28	255862.90	MXN	\N	\N	\N	\N	FACT-0057	PAGO FECHA DISTINTA 0057	BBVA	ABONO	\N	{"id_pago": "PAG-00077", "fecha_pago": "2026-09-28", "banco": "BBVA", "importe_pagado": 255862.9, "referencia_pago": "FACT-0057", "concepto": "PAGO FECHA DISTINTA 0057", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
466	5	FUENTE_B	PAG-00078	FACT-0058	2026-10-22	111831.80	MXN	\N	\N	\N	\N	FACT-0058	PAGO FECHA DISTINTA 0058	Banamex	ABONO	\N	{"id_pago": "PAG-00078", "fecha_pago": "2026-10-22", "banco": "Banamex", "importe_pagado": 111831.8, "referencia_pago": "FACT-0058", "concepto": "PAGO FECHA DISTINTA 0058", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
467	5	FUENTE_B	PAG-00079	FACT-0059	2026-11-10	122818.64	MXN	\N	\N	\N	\N	FACT-0059	PAGO FECHA DISTINTA 0059	Santander	ABONO	\N	{"id_pago": "PAG-00079", "fecha_pago": "2026-11-10", "banco": "Santander", "importe_pagado": 122818.64, "referencia_pago": "FACT-0059", "concepto": "PAGO FECHA DISTINTA 0059", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
468	5	FUENTE_B	PAG-00080	FACT-0060	2026-11-21	259876.52	MXN	\N	\N	\N	\N	FACT-0060	PAGO FECHA DISTINTA 0060	Santander	ABONO	\N	{"id_pago": "PAG-00080", "fecha_pago": "2026-11-21", "banco": "Santander", "importe_pagado": 259876.52, "referencia_pago": "FACT-0060", "concepto": "PAGO FECHA DISTINTA 0060", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
469	5	FUENTE_B	PAG-00081	FACT-0061	2026-10-29	182451.17	MXN	\N	\N	\N	\N	FACT-0061	PAGO FECHA DISTINTA 0061	Santander	ABONO	\N	{"id_pago": "PAG-00081", "fecha_pago": "2026-10-29", "banco": "Santander", "importe_pagado": 182451.17, "referencia_pago": "FACT-0061", "concepto": "PAGO FECHA DISTINTA 0061", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
470	5	FUENTE_B	PAG-00082	FACT-0062	2026-10-28	481261.20	MXN	\N	\N	\N	\N	FACT-0062	PAGO FECHA DISTINTA 0062	Santander	ABONO	\N	{"id_pago": "PAG-00082", "fecha_pago": "2026-10-28", "banco": "Santander", "importe_pagado": 481261.2, "referencia_pago": "FACT-0062", "concepto": "PAGO FECHA DISTINTA 0062", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
471	5	FUENTE_B	PAG-00083	FACT-0063	2026-10-31	249127.00	MXN	\N	\N	\N	\N	FACT-0063	PAGO FECHA DISTINTA 0063	Banorte	ABONO	\N	{"id_pago": "PAG-00083", "fecha_pago": "2026-10-31", "banco": "Banorte", "importe_pagado": 249127.0, "referencia_pago": "FACT-0063", "concepto": "PAGO FECHA DISTINTA 0063", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
472	5	FUENTE_B	PAG-00084	FACT-0064	2026-10-27	19406.59	MXN	\N	\N	\N	\N	FACT-0064	PAGO FECHA DISTINTA 0064	Banorte	ABONO	\N	{"id_pago": "PAG-00084", "fecha_pago": "2026-10-27", "banco": "Banorte", "importe_pagado": 19406.59, "referencia_pago": "FACT-0064", "concepto": "PAGO FECHA DISTINTA 0064", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
473	5	FUENTE_B	PAG-00085	FACT-0065	2026-12-20	251836.83	MXN	\N	\N	\N	\N	FACT-0065	PAGO FECHA DISTINTA 0065	HSBC	ABONO	\N	{"id_pago": "PAG-00085", "fecha_pago": "2026-12-20", "banco": "HSBC", "importe_pagado": 251836.83, "referencia_pago": "FACT-0065", "concepto": "PAGO FECHA DISTINTA 0065", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
474	5	FUENTE_B	PAG-00086	\N	2026-09-20	140044.59	MXN	\N	\N	\N	\N	\N	PAGO INCOMPLETO	BBVA	ABONO	\N	{"id_pago": "PAG-00086", "fecha_pago": "2026-09-20", "banco": "BBVA", "importe_pagado": 140044.59, "referencia_pago": null, "concepto": "PAGO INCOMPLETO", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
475	5	FUENTE_B	PAG-00087	FACT-0067	2026-12-15	0.00	MXN	\N	\N	\N	\N	FACT-0067	PAGO INCOMPLETO	BBVA	ABONO	\N	{"id_pago": "PAG-00087", "fecha_pago": "2026-12-15", "banco": "BBVA", "importe_pagado": null, "referencia_pago": "FACT-0067", "concepto": "PAGO INCOMPLETO", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
476	5	FUENTE_B	PAG-00089	\N	2026-11-14	296755.67	MXN	\N	\N	\N	\N	\N	PAGO INCOMPLETO	HSBC	ABONO	\N	{"id_pago": "PAG-00089", "fecha_pago": "2026-11-14", "banco": "HSBC", "importe_pagado": 296755.67, "referencia_pago": null, "concepto": "PAGO INCOMPLETO", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
477	5	FUENTE_B	PAG-00090	FACT-0070	2026-10-02	0.00	MXN	\N	\N	\N	\N	FACT-0070	PAGO INCOMPLETO	Banamex	ABONO	\N	{"id_pago": "PAG-00090", "fecha_pago": "2026-10-02", "banco": "Banamex", "importe_pagado": null, "referencia_pago": "FACT-0070", "concepto": "PAGO INCOMPLETO", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
478	5	FUENTE_B	PAG-00091	FACT-00	2026-11-08	184523.78	MXN	\N	\N	\N	\N	FACT-00	PAGO AMBIGUO FACT-00	BBVA	ABONO	\N	{"id_pago": "PAG-00091", "fecha_pago": "2026-11-08", "banco": "BBVA", "importe_pagado": 184523.78, "referencia_pago": "FACT-00", "concepto": "PAGO AMBIGUO FACT-00", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
479	5	FUENTE_B	PAG-00092	FACT-00	2026-11-30	417815.95	MXN	\N	\N	\N	\N	FACT-00	PAGO AMBIGUO FACT-00	Banamex	ABONO	\N	{"id_pago": "PAG-00092", "fecha_pago": "2026-11-30", "banco": "Banamex", "importe_pagado": 417815.95, "referencia_pago": "FACT-00", "concepto": "PAGO AMBIGUO FACT-00", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
480	5	FUENTE_B	PAG-00093	FACT-00	2026-12-13	295855.58	MXN	\N	\N	\N	\N	FACT-00	PAGO AMBIGUO FACT-00	BBVA	ABONO	\N	{"id_pago": "PAG-00093", "fecha_pago": "2026-12-13", "banco": "BBVA", "importe_pagado": 295855.58, "referencia_pago": "FACT-00", "concepto": "PAGO AMBIGUO FACT-00", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
481	5	FUENTE_B	PAG-00094	FACT-00	2026-11-27	174984.33	MXN	\N	\N	\N	\N	FACT-00	PAGO AMBIGUO FACT-00	BBVA	ABONO	\N	{"id_pago": "PAG-00094", "fecha_pago": "2026-11-27", "banco": "BBVA", "importe_pagado": 174984.33, "referencia_pago": "FACT-00", "concepto": "PAGO AMBIGUO FACT-00", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
482	5	FUENTE_B	PAG-00095	FACT-00	2026-09-25	419017.34	MXN	\N	\N	\N	\N	FACT-00	PAGO AMBIGUO FACT-00	BBVA	ABONO	\N	{"id_pago": "PAG-00095", "fecha_pago": "2026-09-25", "banco": "BBVA", "importe_pagado": 419017.34, "referencia_pago": "FACT-00", "concepto": "PAGO AMBIGUO FACT-00", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
483	5	FUENTE_B	PAG-00096	FACT-00	2026-11-15	438792.34	MXN	\N	\N	\N	\N	FACT-00	PAGO AMBIGUO FACT-00	HSBC	ABONO	\N	{"id_pago": "PAG-00096", "fecha_pago": "2026-11-15", "banco": "HSBC", "importe_pagado": 438792.34, "referencia_pago": "FACT-00", "concepto": "PAGO AMBIGUO FACT-00", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
484	5	FUENTE_B	PAG-00097	FACT-00	2026-10-17	131153.76	MXN	\N	\N	\N	\N	FACT-00	PAGO AMBIGUO FACT-00	Banorte	ABONO	\N	{"id_pago": "PAG-00097", "fecha_pago": "2026-10-17", "banco": "Banorte", "importe_pagado": 131153.76, "referencia_pago": "FACT-00", "concepto": "PAGO AMBIGUO FACT-00", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
485	5	FUENTE_B	PAG-00098	FACT-00	2026-11-09	441435.54	MXN	\N	\N	\N	\N	FACT-00	PAGO AMBIGUO FACT-00	Banamex	ABONO	\N	{"id_pago": "PAG-00098", "fecha_pago": "2026-11-09", "banco": "Banamex", "importe_pagado": 441435.54, "referencia_pago": "FACT-00", "concepto": "PAGO AMBIGUO FACT-00", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
486	5	FUENTE_B	PAG-00099	FACT-00	2026-10-29	423483.91	MXN	\N	\N	\N	\N	FACT-00	PAGO AMBIGUO FACT-00	HSBC	ABONO	\N	{"id_pago": "PAG-00099", "fecha_pago": "2026-10-29", "banco": "HSBC", "importe_pagado": 423483.91, "referencia_pago": "FACT-00", "concepto": "PAGO AMBIGUO FACT-00", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
487	5	FUENTE_B	PAG-00100	FACT-00	2026-11-22	425613.30	MXN	\N	\N	\N	\N	FACT-00	PAGO AMBIGUO FACT-00	HSBC	ABONO	\N	{"id_pago": "PAG-00100", "fecha_pago": "2026-11-22", "banco": "HSBC", "importe_pagado": 425613.3, "referencia_pago": "FACT-00", "concepto": "PAGO AMBIGUO FACT-00", "tipo_movimiento": "ABONO"}	2026-12-18 20:18:28.831516
\.


--
-- Data for Name: password_reset_tokens; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.password_reset_tokens (id, user_id, token_hash, expires_at, used, created_at) FROM stdin;
1	3	19f0d8d8d4ae0e83252657edb2778b1e07035cc1b291c0d1be87843af131b97e	2026-12-17 18:21:50.540643+00	f	2026-12-17 17:21:50.535053+00
2	3	70931ec4d70ce5cb60716fc9e753c608888d2625158a200bff165102c02033eb	2026-12-17 19:01:17.713666+00	f	2026-12-17 18:01:17.708997+00
3	3	2c1d0a3d2edd7eb545a6c18c757e3a1c548d1f1fb74bb8ab9e6bf3d09941b0e4	2026-12-17 19:18:28.33778+00	f	2026-12-17 18:18:28.332498+00
4	3	60d6b9fc7bc6257e544d3115421549497387980e563a294a52a07ce533ee7a2c	2026-12-17 19:30:40.82526+00	t	2026-12-17 18:30:40.814414+00
\.


--
-- Data for Name: reconciliation_batches; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.reconciliation_batches (id, executed_at, total_pairs_analyzed, matched_exact, matched_possible, discrepancies, pending_review, duplicates_detected, unmatched_source_a, unmatched_source_b) FROM stdin;
\.


--
-- Data for Name: reconciliation_details; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.reconciliation_details (id, result_id, financial_record_id, role) FROM stdin;
\.


--
-- Data for Name: reconciliation_results; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.reconciliation_results (id, batch_id, source_a_record_id, source_b_record_id, status, match_type, confidence_score, amount_difference, date_difference_days, reference_match, explanation, created_at, updated_at) FROM stdin;
\.


--
-- Data for Name: upload_batches; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.upload_batches (id, filename, sheet_name, source_type, status, uploaded_by, uploaded_at, total_rows, valid_rows, error_rows, ready_for_reconciliation, processing_summary) FROM stdin;
\.


--
-- Data for Name: users; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.users (id, email, password_hash, full_name, role, is_active, created_at, updated_at) FROM stdin;
3	cfpalaciwalker@gmail.com	$2b$12$sQvr88e/2Zu56mQ/hFgJrubpQIKmx2hbpXRQ8uXRbPBAEPSFyPSpG	Carlo Palacios	ANALISTA_OPERACIONES	t	2026-12-17 06:22:19.676973	2026-12-17 18:37:13.893512
5	carlos_palacios35@hotmail.com	$2b$12$5.5CJIU9Jv7j/u.5RMGrE.X28DXJP3Gt9CP7WmBfn72yB/9d2135q	Fernando Sanchez	ANALISTA_OPERACIONES	f	2026-12-17 19:56:37.695844	2026-12-17 19:59:53.857727
4	london2024m@gmail.com	$2b$12$kQRkDqOMku1PEo652CYeHuhFoiJjPRfb7OJpu9EJaZ6kiUr3w3dOq	Fernando Palacios	ADMIN_FINANCIERO	t	2026-12-17 16:20:46.212507	2026-12-18 20:18:34.162582
\.


--
-- Name: ai_analyses_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.ai_analyses_id_seq', 1, false);


--
-- Name: audit_logs_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.audit_logs_id_seq', 1, false);


--
-- Name: exchange_rates_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.exchange_rates_id_seq', 1, false);


--
-- Name: file_uploads_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.file_uploads_id_seq', 5, true);


--
-- Name: financial_records_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.financial_records_id_seq', 487, true);


--
-- Name: password_reset_tokens_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.password_reset_tokens_id_seq', 4, true);


--
-- Name: reconciliation_batches_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.reconciliation_batches_id_seq', 1, false);


--
-- Name: reconciliation_details_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.reconciliation_details_id_seq', 1, false);


--
-- Name: reconciliation_results_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.reconciliation_results_id_seq', 1, false);


--
-- Name: users_id_seq; Type: SEQUENCE SET; Schema: public; Owner: postgres
--

SELECT pg_catalog.setval('public.users_id_seq', 5, true);


--
-- Name: ai_analyses ai_analyses_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.ai_analyses
    ADD CONSTRAINT ai_analyses_pkey PRIMARY KEY (id);


--
-- Name: alembic_version alembic_version_pkc; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);


--
-- Name: audit_logs audit_logs_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_pkey PRIMARY KEY (id);


--
-- Name: exchange_rates exchange_rates_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.exchange_rates
    ADD CONSTRAINT exchange_rates_pkey PRIMARY KEY (id);


--
-- Name: file_uploads file_uploads_file_reference_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.file_uploads
    ADD CONSTRAINT file_uploads_file_reference_key UNIQUE (file_reference);


--
-- Name: file_uploads file_uploads_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.file_uploads
    ADD CONSTRAINT file_uploads_pkey PRIMARY KEY (id);


--
-- Name: financial_records financial_records_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.financial_records
    ADD CONSTRAINT financial_records_pkey PRIMARY KEY (id);


--
-- Name: password_reset_tokens password_reset_tokens_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.password_reset_tokens
    ADD CONSTRAINT password_reset_tokens_pkey PRIMARY KEY (id);


--
-- Name: password_reset_tokens password_reset_tokens_token_hash_key; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.password_reset_tokens
    ADD CONSTRAINT password_reset_tokens_token_hash_key UNIQUE (token_hash);


--
-- Name: reconciliation_batches reconciliation_batches_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.reconciliation_batches
    ADD CONSTRAINT reconciliation_batches_pkey PRIMARY KEY (id);


--
-- Name: reconciliation_details reconciliation_details_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.reconciliation_details
    ADD CONSTRAINT reconciliation_details_pkey PRIMARY KEY (id);


--
-- Name: reconciliation_results reconciliation_results_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.reconciliation_results
    ADD CONSTRAINT reconciliation_results_pkey PRIMARY KEY (id);


--
-- Name: upload_batches upload_batches_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.upload_batches
    ADD CONSTRAINT upload_batches_pkey PRIMARY KEY (id);


--
-- Name: users users_pkey; Type: CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.users
    ADD CONSTRAINT users_pkey PRIMARY KEY (id);


--
-- Name: ix_ai_analyses_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_ai_analyses_id ON public.ai_analyses USING btree (id);


--
-- Name: ix_ai_analyses_reconciliation_result_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_ai_analyses_reconciliation_result_id ON public.ai_analyses USING btree (reconciliation_result_id);


--
-- Name: ix_audit_logs_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_audit_logs_id ON public.audit_logs USING btree (id);


--
-- Name: ix_audit_logs_reconciliation_result_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_audit_logs_reconciliation_result_id ON public.audit_logs USING btree (reconciliation_result_id);


--
-- Name: ix_exchange_rates_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_exchange_rates_id ON public.exchange_rates USING btree (id);


--
-- Name: ix_file_uploads_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_file_uploads_id ON public.file_uploads USING btree (id);


--
-- Name: ix_financial_records_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_financial_records_id ON public.financial_records USING btree (id);


--
-- Name: ix_financial_records_invoice_number; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_financial_records_invoice_number ON public.financial_records USING btree (invoice_number);


--
-- Name: ix_financial_records_transaction_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_financial_records_transaction_id ON public.financial_records USING btree (transaction_id);


--
-- Name: ix_financial_records_upload_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_financial_records_upload_id ON public.financial_records USING btree (upload_id);


--
-- Name: ix_reconciliation_batches_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_reconciliation_batches_id ON public.reconciliation_batches USING btree (id);


--
-- Name: ix_reconciliation_details_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_reconciliation_details_id ON public.reconciliation_details USING btree (id);


--
-- Name: ix_reconciliation_results_batch_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_reconciliation_results_batch_id ON public.reconciliation_results USING btree (batch_id);


--
-- Name: ix_reconciliation_results_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_reconciliation_results_id ON public.reconciliation_results USING btree (id);


--
-- Name: ix_upload_batches_source_type; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_upload_batches_source_type ON public.upload_batches USING btree (source_type);


--
-- Name: ix_upload_batches_status; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_upload_batches_status ON public.upload_batches USING btree (status);


--
-- Name: ix_upload_batches_uploaded_by; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_upload_batches_uploaded_by ON public.upload_batches USING btree (uploaded_by);


--
-- Name: ix_users_email; Type: INDEX; Schema: public; Owner: postgres
--

CREATE UNIQUE INDEX ix_users_email ON public.users USING btree (email);


--
-- Name: ix_users_id; Type: INDEX; Schema: public; Owner: postgres
--

CREATE INDEX ix_users_id ON public.users USING btree (id);


--
-- Name: ai_analyses ai_analyses_reconciliation_result_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.ai_analyses
    ADD CONSTRAINT ai_analyses_reconciliation_result_id_fkey FOREIGN KEY (reconciliation_result_id) REFERENCES public.reconciliation_results(id);


--
-- Name: audit_logs audit_logs_reconciliation_result_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_reconciliation_result_id_fkey FOREIGN KEY (reconciliation_result_id) REFERENCES public.reconciliation_results(id);


--
-- Name: audit_logs audit_logs_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.audit_logs
    ADD CONSTRAINT audit_logs_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: file_uploads file_uploads_uploaded_by_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.file_uploads
    ADD CONSTRAINT file_uploads_uploaded_by_fkey FOREIGN KEY (uploaded_by) REFERENCES public.users(id);


--
-- Name: financial_records financial_records_upload_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.financial_records
    ADD CONSTRAINT financial_records_upload_id_fkey FOREIGN KEY (upload_id) REFERENCES public.file_uploads(id);


--
-- Name: password_reset_tokens password_reset_tokens_user_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.password_reset_tokens
    ADD CONSTRAINT password_reset_tokens_user_id_fkey FOREIGN KEY (user_id) REFERENCES public.users(id);


--
-- Name: reconciliation_details reconciliation_details_financial_record_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.reconciliation_details
    ADD CONSTRAINT reconciliation_details_financial_record_id_fkey FOREIGN KEY (financial_record_id) REFERENCES public.financial_records(id);


--
-- Name: reconciliation_details reconciliation_details_result_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.reconciliation_details
    ADD CONSTRAINT reconciliation_details_result_id_fkey FOREIGN KEY (result_id) REFERENCES public.reconciliation_results(id);


--
-- Name: reconciliation_results reconciliation_results_batch_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.reconciliation_results
    ADD CONSTRAINT reconciliation_results_batch_id_fkey FOREIGN KEY (batch_id) REFERENCES public.reconciliation_batches(id);


--
-- Name: reconciliation_results reconciliation_results_source_a_record_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.reconciliation_results
    ADD CONSTRAINT reconciliation_results_source_a_record_id_fkey FOREIGN KEY (source_a_record_id) REFERENCES public.financial_records(id);


--
-- Name: reconciliation_results reconciliation_results_source_b_record_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: postgres
--

ALTER TABLE ONLY public.reconciliation_results
    ADD CONSTRAINT reconciliation_results_source_b_record_id_fkey FOREIGN KEY (source_b_record_id) REFERENCES public.financial_records(id);


--
-- PostgreSQL database dump complete
--


