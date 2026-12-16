import os
import zipfile
import csv

# Ruta de tu proyecto (según tu imagen)
RUTA_PROYECTO = r"C:\Users\carlo\S1226_EQUIPO_5_AI_Financial_Agent"

# Carpetas y archivos que NO queremos incluir para evitar peso innecesario
EXCLUIR_CARPETAS = {'.git', 'venv', '__pycache__', 'node_modules', '.vscode', 'dist', 'build'}
EXCLUIR_ARCHIVOS = {'.DS_Store', 'Thumbs.db'}

# Extensiones de texto/código que sí queremos leer
EXTENSIONES_TEXTO = {'.py', '.js', '.ts', '.html', '.css', '.json', '.yml', '.yaml', '.md', '.txt', '.env', '.sql', '.sh', '.bat', '.csv'}

def obtener_extension(ruta):
    return os.path.splitext(ruta)[1].lower()

def generar_todo(ruta_base):
    archivo_txt = os.path.join(ruta_base, "RESUMEN_PROYECTO_COMPLETO.txt")
    archivo_zip = os.path.join(ruta_base, "PROYECTO_CODIGO_Y_ARCHIVOS.zip")
    archivo_csv = os.path.join(ruta_base, "INDICE_ARCHIVOS.csv")

    estructura = []
    indice_csv = []

    # 1. Abrir el TXT para escribir estructura y códigos
    with open(archivo_txt, "w", encoding="utf-8") as out_txt:
        out_txt.write("==================================================\n")
        out_txt.write("ESTRUCTURA Y CÓDIGO DEL PROYECTO\n")
        out_txt.write(f"Ruta: {ruta_base}\n")
        out_txt.write("==================================================\n\n")
        out_txt.write("--- ESTRUCTURA DE CARPETAS Y ARCHIVOS ---\n")

        # Recorrer el proyecto
        for root, dirs, files in os.walk(ruta_base):
            # Filtrar carpetas excluidas
            dirs[:] = [d for d in dirs if d not in EXCLUIR_CARPETAS]

            nivel = root.replace(ruta_base, "").count(os.sep)
            indentacion = "    " * nivel
            nombre_carpeta = os.path.basename(root)

            if nombre_carpeta:
                estructura.append(f"{indentacion}📁 {nombre_carpeta}/")
                out_txt.write(f"{indentacion}📁 {nombre_carpeta}/\n")

            for file in files:
                if file in EXCLUIR_ARCHIVOS or file in {"RESUMEN_PROYECTO_COMPLETO.txt", "PROYECTO_CODIGO_Y_ARCHIVOS.zip", "INDICE_ARCHIVOS.csv"}:
                    continue

                ruta_completa = os.path.join(root, file)
                ruta_relativa = os.path.relpath(ruta_completa, ruta_base)
                ext = obtener_extension(file)
                tamano_kb = round(os.path.getsize(ruta_completa) / 1024, 2)

                estructura.append(f"{indentacion}    📄 {file}")
                out_txt.write(f"{indentacion}    📄 {file}\n")

                # Guardar en CSV para filtrado
                indice_csv.append([ruta_relativa, nombre_carpeta, file, ext, tamano_kb])

        out_txt.write("\n\n==================================================\n")
        out_txt.write("CÓDIGO DE LOS ARCHIVOS DE TEXTO\n")
        out_txt.write("==================================================\n\n")

        # 2. Escribir el contenido de los archivos de código/texto
        for root, dirs, files in os.walk(ruta_base):
            dirs[:] = [d for d in dirs if d not in EXCLUIR_CARPETAS]
            for file in files:
                if file in EXCLUIR_ARCHIVOS:
                    continue

                ruta_completa = os.path.join(root, file)
                ruta_relativa = os.path.relpath(ruta_completa, ruta_base)
                ext = obtener_extension(file)

                if ext in EXTENSIONES_TEXTO or file == '.env':
                    try:
                        with open(ruta_completa, "r", encoding="utf-8", errors="ignore") as f:
                            contenido = f.read()
                    except Exception as e:
                        contenido = f"[No se pudo leer el archivo: {e}]"

                    out_txt.write(f"\n{'='*60}\n")
                    out_txt.write(f"ARCHIVO: {ruta_relativa}\n")
                    out_txt.write(f"{'='*60}\n")
                    out_txt.write(contenido)
                    out_txt.write("\n")

    # 3. Crear CSV índice
    with open(archivo_csv, "w", newline="", encoding="utf-8") as f_csv:
        writer = csv.writer(f_csv)
        writer.writerow(["Ruta Relativa", "Carpeta", "Archivo", "Extensión", "Tamaño (KB)"])
        writer.writerows(indice_csv)

    # 4. Crear archivo ZIP con todo el proyecto (excepto excluidos)
    with zipfile.ZipFile(archivo_zip, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(ruta_base):
            dirs[:] = [d for d in dirs if d not in EXCLUIR_CARPETAS]
            for file in files:
                if file in EXCLUIR_ARCHIVOS or file in {"RESUMEN_PROYECTO_COMPLETO.txt", "PROYECTO_CODIGO_Y_ARCHIVOS.zip", "INDICE_ARCHIVOS.csv"}:
                    continue
                ruta_completa = os.path.join(root, file)
                ruta_relativa = os.path.relpath(ruta_completa, ruta_base)
                zipf.write(ruta_completa, ruta_relativa)

    print("✅ Proceso terminado.")
    print(f"1. Texto con estructura y código: {archivo_txt}")
    print(f"2. ZIP con archivos originales:   {archivo_zip}")
    print(f"3. CSV filtrable de archivos:     {archivo_csv}")

if __name__ == "__main__":
    generar_todo(RUTA_PROYECTO)