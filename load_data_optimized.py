#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Script OPTIMIZADO para cargar datos en MAINTENIX
- Batch de 500 registros
- Ignora tablas OPR_* y LDR_*
- Solo carga tablas que no tienen datos
- Columnas faltantes se llenan con NULL
"""

import oracledb
import pandas as pd
import os
import time
from datetime import datetime
import glob
import re

# Configuracion
DB_USER = "C##MAINTENIX"
DB_PASSWORD = "Maintenix2024"
DB_DSN = "localhost:1521/MXI_VIVA"
MXI_DATA_DIR = "mxi_data"
BATCH_SIZE = 500  # Batch optimizado
LOG_FILE = "data_load_optimized.log"

# Tablas a ignorar (prefijos)
IGNORE_PREFIXES = ('OPR_', 'LDR_')

def log(msg):
    """Escribir mensaje al log y consola"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {msg}"
    print(line, flush=True)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(line + "\n")
        f.flush()

def get_table_columns(cursor, table_name):
    """Obtener columnas de una tabla"""
    cursor.execute("""
        SELECT column_name, data_type, nullable, data_default
        FROM user_tab_columns
        WHERE table_name = :tname
        ORDER BY column_id
    """, {'tname': table_name.upper()})
    return {row[0]: {'type': row[1], 'nullable': row[2], 'default': row[3]}
            for row in cursor.fetchall()}

def get_tables_with_data(cursor):
    """Obtener tablas que ya tienen datos (rapido)"""
    cursor.execute("SELECT table_name FROM user_tables")
    tables = [r[0] for r in cursor.fetchall()]

    tables_with_data = set()
    for t in tables:
        try:
            cursor.execute(f'SELECT 1 FROM "{t}" WHERE ROWNUM = 1')
            if cursor.fetchone():
                tables_with_data.add(t)
        except:
            pass
    return tables_with_data

def get_csv_files():
    """Obtener lista de archivos CSV ordenados, excluyendo OPR_* y LDR_*"""
    pattern = os.path.join(MXI_DATA_DIR, "*.csv")
    files = glob.glob(pattern)

    # Filtrar archivos
    filtered = []
    for f in files:
        basename = os.path.basename(f).upper()
        if not any(basename.startswith(prefix) for prefix in IGNORE_PREFIXES):
            filtered.append(f)

    return sorted(filtered)

def get_table_name_from_file(filename):
    """Extraer nombre de tabla del archivo CSV"""
    basename = os.path.basename(filename)
    name = os.path.splitext(basename)[0]

    match = re.match(r'^(.+?)_(\d+)$', name)
    if match:
        return match.group(1).upper(), True
    return name.upper(), False

def convert_value(val, col_type):
    """Convertir valor al tipo correcto para Oracle"""
    if pd.isna(val):
        return None

    if col_type in ('NUMBER', 'FLOAT'):
        try:
            s = str(val)
            return float(s) if '.' in s else int(float(s))
        except:
            return None
    elif col_type == 'DATE' or 'TIMESTAMP' in col_type:
        try:
            if isinstance(val, str):
                return pd.to_datetime(val).to_pydatetime()
            return val
        except:
            return None
    else:
        # VARCHAR2, CLOB, etc.
        s = str(val) if val is not None else None
        if s and len(s) > 4000:
            s = s[:4000]  # Truncar si es muy largo
        return s

def load_csv_to_table(cursor, conn, csv_file, cols_info, table_name):
    """Cargar un archivo CSV en su tabla - OPTIMIZADO"""
    try:
        # Leer CSV
        df = pd.read_csv(csv_file, sep='|', low_memory=False,
                        on_bad_lines='skip', encoding='utf-8')

        if df.empty:
            return 0, "vacio"

        # Normalizar nombres de columnas
        df.columns = [c.upper().strip() for c in df.columns]

        # Filtrar solo columnas que existen en la tabla
        valid_cols = [c for c in df.columns if c in cols_info]
        if not valid_cols:
            return None, "sin columnas coincidentes"

        df = df[valid_cols]

        # Preparar INSERT
        col_names = ", ".join([f'"{c}"' for c in valid_cols])
        placeholders = ", ".join([f":{i+1}" for i in range(len(valid_cols))])
        sql = f'INSERT INTO "{table_name}" ({col_names}) VALUES ({placeholders})'

        rows_inserted = 0
        errors = 0

        # Preparar todos los datos primero
        all_data = []
        for _, row in df.iterrows():
            row_data = tuple(
                convert_value(row[col], cols_info[col]['type'])
                for col in valid_cols
            )
            all_data.append(row_data)

        # Insertar en batches
        for i in range(0, len(all_data), BATCH_SIZE):
            batch = all_data[i:i+BATCH_SIZE]

            try:
                cursor.executemany(sql, batch)
                rows_inserted += len(batch)
            except oracledb.Error as e:
                # Fallback: insertar uno por uno
                for row in batch:
                    try:
                        cursor.execute(sql, row)
                        rows_inserted += 1
                    except:
                        errors += 1

        conn.commit()

        if errors > 0:
            return rows_inserted, f"OK ({errors} errores)"
        return rows_inserted, "OK"

    except Exception as e:
        return None, str(e)[:100]

def main():
    # Iniciar log
    with open(LOG_FILE, 'w', encoding='utf-8') as f:
        f.write("")

    log("=" * 70)
    log("CARGA OPTIMIZADA DE DATOS - MAINTENIX")
    log(f"Batch size: {BATCH_SIZE}")
    log("=" * 70)
    log("")

    # Conectar
    log(f"Conectando a {DB_DSN}...")
    conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    cursor = conn.cursor()

    # Configurar para mejor rendimiento
    cursor.arraysize = BATCH_SIZE

    log("[OK] Conectado")
    log("")

    # Obtener tablas con datos
    log("Verificando tablas con datos existentes...")
    tables_with_data = get_tables_with_data(cursor)
    log(f"[OK] {len(tables_with_data)} tablas ya tienen datos")
    log("")

    # Obtener estructura de tablas
    log("Obteniendo estructura de tablas...")
    cursor.execute("SELECT table_name FROM user_tables ORDER BY table_name")
    all_tables = [row[0] for row in cursor.fetchall()]

    table_columns = {}
    for table in all_tables:
        table_columns[table] = get_table_columns(cursor, table)
    log(f"[OK] {len(all_tables)} tablas en esquema")
    log("")

    # Obtener archivos CSV (filtrados)
    csv_files = get_csv_files()
    log(f"Archivos CSV (sin OPR_/LDR_): {len(csv_files)}")

    # Agrupar por tabla
    files_by_table = {}
    for f in csv_files:
        table_name, _ = get_table_name_from_file(f)
        if table_name not in files_by_table:
            files_by_table[table_name] = []
        files_by_table[table_name].append(f)

    log(f"Tablas unicas: {len(files_by_table)}")

    # Filtrar tablas pendientes
    pending = {t: files for t, files in files_by_table.items()
               if t not in tables_with_data and t in table_columns}

    log(f"Tablas pendientes: {len(pending)}")
    log("")
    log("Iniciando carga...")

    if not pending:
        log("No hay tablas pendientes de cargar!")
        conn.close()
        return

    # Procesar
    loaded = 0
    failed = 0
    skipped = 0
    total_rows = 0
    start_time = time.time()

    for i, (table_name, files) in enumerate(sorted(pending.items())):
        # Mostrar qué tabla se está procesando
        print(f"Procesando: {table_name}...", end=" ", flush=True)

        cols_info = table_columns[table_name]
        table_rows = 0
        table_errors = []

        for csv_file in sorted(files):
            rows, status = load_csv_to_table(cursor, conn, csv_file, cols_info, table_name)

            if rows is None:
                table_errors.append(status)
            elif rows > 0:
                table_rows += rows

        if table_rows > 0:
            loaded += 1
            total_rows += table_rows
            elapsed = time.time() - start_time
            rate = total_rows / elapsed if elapsed > 0 else 0
            print(f"{table_rows:,} filas")
            log(f"  [{i+1}/{len(pending)}] {table_name}: {table_rows:,} filas (total: {total_rows:,}, {rate:.0f}/s)")
        elif table_errors:
            failed += 1
            print(f"ERROR: {table_errors[0]}")
            log(f"  [{i+1}/{len(pending)}] {table_name}: ERROR - {table_errors[0]}")
        else:
            skipped += 1
            print("vacia")
            # Mostrar progreso cada 50 tablas saltadas
            if skipped % 50 == 0:
                log(f"  [{i+1}/{len(pending)}] ... {skipped} tablas vacias saltadas")

    elapsed = time.time() - start_time

    log("")
    log("=" * 70)
    log("RESUMEN")
    log("=" * 70)
    log(f"  Tablas procesadas: {len(pending)}")
    log(f"  Tablas cargadas: {loaded}")
    log(f"  Tablas saltadas (vacias): {skipped}")
    log(f"  Tablas fallidas: {failed}")
    log(f"  Total filas: {total_rows:,}")
    log(f"  Tiempo: {elapsed:.1f} segundos")
    log(f"  Velocidad: {total_rows/elapsed:.0f} filas/segundo" if elapsed > 0 else "")
    log("")

    # Estado final
    final_count = len(get_tables_with_data(cursor))
    log(f"ESTADO FINAL: {final_count} tablas con datos")

    conn.close()

if __name__ == "__main__":
    main()
