#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Extractor de estructura y código del proyecto.
Genera:
  1) Un .txt ordenado con árbol de carpetas + contenido de cada archivo.
  2) Un .txt con la estructura de la base de datos (tablas/columnas) si se detecta.
Excluye carpetas/archivos configurados en EXCLUDED_*.
"""

import os
import sys
import re
import json
import sqlite3
import datetime
from pathlib import Path

# ============================================================
# CONFIGURACIÓN DE EXCLUSIONES  (todo en minúsculas, sin barras)
# ============================================================
EXCLUDED_DIRS = {
    "frontend",
    "src",                     # <-- ojo: si 'src' es tu código backend, quítalo de aquí
    "node_modules",
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    "env",
    ".idea",
    ".vscode",
    "dist",
    "build",
    ".pytest_cache",
    "migrations",              # quítalo si quieres ver migraciones
}

EXCLUDED_FILES = {
    "extract_project.py",
    "manual_ramas_backend_ai_financial_agent.pd",
    "manual_ramas_backend_ai_financial_agent.pdf",
    "project_dump_20261217_232930.txt",
    "proyecto_completo.txt",
    "qué es lo que quieren en la solución.docx",
    "que es lo que quieren en la solución.docx",
}

# Extensiones binarias que no se intentan leer como texto
BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".svg",
    ".pdf", ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt",
    ".zip", ".rar", ".7z", ".tar", ".gz", ".exe", ".dll", ".so",
    ".pyc", ".pyo", ".class", ".jar", ".mp3", ".mp4", ".avi",
    ".mov", ".woff", ".woff2", ".ttf", ".eot", ".db", ".sqlite",
    ".sqlite3", ".lock",
}

# Extensiones de código/texto que sí queremos incluir
TEXT_EXTS = {
    ".py", ".js", ".ts", ".jsx", ".tsx", ".json", ".yaml", ".yml",
    ".toml", ".ini", ".cfg", ".env", ".txt", ".md", ".rst", ".sql",
    ".html", ".css", ".scss", ".less", ".xml", ".sh", ".bat", ".ps1",
    ".java", ".go", ".rb", ".php", ".c", ".cpp", ".h", ".hpp",
    ".dockerfile", ".gitignore", ".editorconfig",
}

# ============================================================
# UTILIDADES
# ============================================================
def norm(s: str) -> str:
    """Normaliza a minúsculas y sin espacios extremos."""
    return s.strip().lower()


def is_excluded_dir(dir_path: Path, root: Path) -> bool:
    """Verifica si una carpeta debe excluirse (por nombre o ruta relativa)."""
    try:
        rel = dir_path.resolve().relative_to(root.resolve())
    except ValueError:
        return True  # fuera del root
    parts = [norm(p) for p in rel.parts]
    # Excluir si CUALQUIER segmento de la ruta relativa está en EXCLUDED_DIRS
    return any(part in EXCLUDED_DIRS for part in parts)


def is_excluded_file(file_path: Path, root: Path) -> bool:
    """Verifica si un archivo debe excluirse."""
    name = norm(file_path.name)
    if name in EXCLUDED_FILES:
        return True
    # También por extensión binaria
    if file_path.suffix.lower() in BINARY_EXTS:
        return True
    return False


def human_size(num_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if num_bytes < 1024:
            return f"{num_bytes:.1f} {unit}"
        num_bytes /= 1024
    return f"{num_bytes:.1f} TB"


def read_text_safe(path: Path, max_bytes: int = 2 * 1024 * 1024) -> str:
    """Lee un archivo como texto, con límite de tamaño y manejo de errores."""
    try:
        size = path.stat().st_size
        if size > max_bytes:
            return f"[ARCHIVO OMITIDO: {human_size(size)} excede el límite de {human_size(max_bytes)}]"
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except Exception as e:
        return f"[ERROR AL LEER: {e}]"


# ============================================================
# RECOLECCIÓN DE ARCHIVOS
# ============================================================
def collect_files(root: Path):
    """Recorre el proyecto y devuelve lista de archivos permitidos."""
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        current = Path(dirpath)
        # Filtrar carpetas excluidas ANTES de descender (podado)
        dirnames[:] = [
            d for d in dirnames
            if not is_excluded_dir(current / d, root)
        ]
        for fn in filenames:
            fp = current / fn
            if is_excluded_file(fp, root):
                continue
            files.append(fp)
    return sorted(files, key=lambda p: str(p).lower())


# ============================================================
# ÁRBOL DE ESTRUCTURA
# ============================================================
def build_tree(files, root: Path) -> str:
    """Construye un árbol ASCII ordenado a partir de la lista de archivos."""
    tree = {}
    for f in files:
        rel = f.relative_to(root)
        parts = rel.parts
        node = tree
        for p in parts[:-1]:
            node = node.setdefault(p, {})
        node.setdefault("__files__", []).append(parts[-1])

    lines = [f"{root.name}/"]

    def render(node, prefix=""):
        # Primero carpetas, luego archivos, todo ordenado
        dirs = sorted(k for k in node.keys() if k != "__files__")
        files_here = sorted(node.get("__files__", []))
        entries = [(d, "dir") for d in dirs] + [(f, "file") for f in files_here]
        for i, (name, kind) in enumerate(entries):
            is_last = i == len(entries) - 1
            connector = "└── " if is_last else "├── "
            if kind == "dir":
                lines.append(f"{prefix}{connector}{name}/")
                render(node[name], prefix + ("    " if is_last else "│   "))
            else:
                lines.append(f"{prefix}{connector}{name}")

    render(tree)
    return "\n".join(lines)


# ============================================================
# EXTRACCIÓN DE BASE DE DATOS
# ============================================================
def extract_sqlite_db(db_path: Path) -> str:
    """Extrae esquema de una base SQLite (.db, .sqlite, .sqlite3)."""
    out = [f"\n{'='*80}", f"BASE DE DATOS SQLITE: {db_path.name}", f"{'='*80}"]
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        cur = conn.cursor()
        cur.execute("SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")
        tables = cur.fetchall()
        if not tables:
            out.append("(sin tablas)")
        for tname, sql in tables:
            out.append(f"\n--- TABLA: {tname} ---")
            out.append(sql or "(sin SQL)")
            try:
                cur.execute(f"SELECT COUNT(*) FROM \"{tname}\"")
                cnt = cur.fetchone()[0]
                out.append(f"Registros: {cnt}")
                cur.execute(f"PRAGMA table_info(\"{tname}\")")
                cols = cur.fetchall()
                out.append("Columnas:")
                for c in cols:
                    # cid, name, type, notnull, dflt_value, pk
                    out.append(f"  - {c[1]} {c[2] or ''} {'NOT NULL' if c[3] else ''} {'PK' if c[5] else ''}")
            except Exception as e:
                out.append(f"[error info tabla: {e}]")
        conn.close()
    except Exception as e:
        out.append(f"[ERROR SQLITE: {e}]")
    return "\n".join(out)


def extract_sql_files(files) -> str:
    """Incluye contenido de archivos .sql encontrados (migraciones, dumps)."""
    out = []
    sql_files = [f for f in files if f.suffix.lower() == ".sql"]
    if not sql_files:
        return ""
    out.append(f"\n{'='*80}\nARCHIVOS SQL ENCONTRADOS ({len(sql_files)})\n{'='*80}")
    for f in sql_files:
        out.append(f"\n--- {f.name} ---")
        out.append(read_text_safe(f))
    return "\n".join(out)


def extract_schema_from_models(files, root: Path) -> str:
    """Busca tablas declaradas en modelos Python (SQLAlchemy, Django, etc.)."""
    patterns = [
        re.compile(r"__tablename__\s*=\s*['\"](\w+)['\"]"),
        re.compile(r"db\.Table\(\s*['\"](\w+)['\"]"),
        re.compile(r"class\s+(\w+)\s*\(.*Model.*\)"),
    ]
    found = {}
    for f in files:
        if f.suffix.lower() != ".py":
            continue
        txt = read_text_safe(f, max_bytes=500_000)
        for pat in patterns:
            for m in pat.finditer(txt):
                found.setdefault(m.group(1), []).append(str(f.relative_to(root)))
    if not found:
        return ""
    out = [f"\n{'='*80}\nPOSIBLES TABLAS DETECTADAS EN MODELOS/MIGRACIONES\n{'='*80}"]
    for t, srcs in sorted(found.items()):
        out.append(f"  - {t}  (en: {', '.join(sorted(set(srcs)))})")
    return "\n".join(out)


# ============================================================
# GENERACIÓN DEL VOLCADO
# ============================================================
def generate_dump(root: Path, output_path: Path):
    files = collect_files(root)

    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    parts = []
    parts.append("=" * 80)
    parts.append(f"VOLCADO DEL PROYECTO: {root.name}")
    parts.append(f"Fecha: {timestamp}")
    parts.append(f"Total de archivos incluidos: {len(files)}")
    parts.append("=" * 80)

    # 1) Árbol
    parts.append("\n\n### 1. ESTRUCTURA DE CARPETAS Y ARCHIVOS ###\n")
    parts.append(build_tree(files, root))

    # 2) Resumen de archivos con tamaños
    parts.append("\n\n### 2. LISTADO DE ARCHIVOS (ruta y tamaño) ###\n")
    for f in files:
        try:
            size = human_size(f.stat().st_size)
        except Exception:
            size = "?"
        parts.append(f"  {f.relative_to(root)}  [{size}]")

    # 3) Contenido de cada archivo
    parts.append("\n\n### 3. CONTENIDO DE ARCHIVOS ###\n")
    for f in files:
        rel = f.relative_to(root)
        parts.append("\n" + "=" * 80)
        parts.append(f"ARCHIVO: {rel}")
        parts.append("=" * 80)
        if f.suffix.lower() in TEXT_EXTS or f.suffix == "":
            parts.append(read_text_safe(f))
        else:
            parts.append(f"[EXTENSIÓN NO TEXTO: {f.suffix} — omitido contenido]")

    # 4) Base de datos
    db_section = []
    db_section.append("\n\n### 4. ESTRUCTURA DE BASE DE DATOS ###\n")

    # 4a) SQLite detectados
    dbs = [f for f in files if f.suffix.lower() in {".db", ".sqlite", ".sqlite3"}]
    if dbs:
        for db in dbs:
            db_section.append(extract_sqlite_db(db))
    else:
        db_section.append("(No se encontraron archivos .db/.sqlite/.sqlite3)")

    # 4b) SQL files
    sql_txt = extract_sql_files(files)
    if sql_txt:
        db_section.append(sql_txt)

    # 4c) Modelos
    models_txt = extract_schema_from_models(files, root)
    if models_txt:
        db_section.append(models_txt)

    parts.append("\n".join(db_section))

    # Escritura final
    output_path.write_text("\n".join(parts), encoding="utf-8")
    return output_path, len(files)


# ============================================================
# MAIN
# ============================================================
def main():
    root = Path(__file__).resolve().parent
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    output = root / f"project_dump_{ts}.txt"

    print(f"[INFO] Raíz del proyecto: {root}")
    print(f"[INFO] Exclusiones de carpetas: {sorted(EXCLUDED_DIRS)}")
    print(f"[INFO] Exclusiones de archivos: {sorted(EXCLUDED_FILES)}")

    # Diagnóstico: mostrar qué carpetas de nivel 1 se excluyen
    print("\n[DIAGNÓSTICO] Carpetas de nivel 1 detectadas y su estado:")
    for child in sorted(root.iterdir()):
        if child.is_dir():
            state = "EXCLUIDA" if is_excluded_dir(child, root) else "incluida"
            print(f"  - {child.name:<30} -> {state}")

    out, n = generate_dump(root, output)
    size = human_size(out.stat().st_size)
    print(f"\n[OK] Volcado generado: {out.name}  ({n} archivos, {size})")
    print(f"[OK] Ruta completa: {out}")


if __name__ == "__main__":
    main()