#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Script para continuar carga de datos en MAINTENIX
Detecta tablas ya cargadas y solo procesa las pendientes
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
BATCH_SIZE = 5000  # Batch mas grande para velocidad
LOG_FILE = "data_load_continue.log"

def log(msg):
    """Escribir mensaje al log y consola"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {msg}"
    print(line)
    with open(LOG_FILE, 'a', encoding='utf-8') as f:
        f.write(line + "\n")

def get_table_columns(cursor, table_name):
    """Obtener columnas de una tabla"""
    cursor.execute("""
        SELECT column_name, data_type, nullable
        FROM user_tab_columns
        WHERE table_name = :tname
        ORDER BY column_id
    """, {'tname': table_name.upper()})
    return {row[0]: {'type': row[1], 'nullable': row[2]} for row in cursor.fetchall()}

def get_tables_with_data(cursor):
    """Obtener tablas que ya tienen datos"""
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
    """Obtener lista de archivos CSV ordenados"""
    pattern = os.path.join(MXI_DATA_DIR, "*.csv")
    files = glob.glob(pattern)
    return sorted(files)

def get_table_name_from_file(filename):
    """Extraer nombre de tabla del archivo CSV"""
    basename = os.path.basename(filename)
    name = os.path.splitext(basename)[0]

    # Remover sufijos numericos (ej: EVT_STAGE_1 -> EVT_STAGE)
    match = re.match(r'^(.+?)_(\d+)$', name)
    if match:
        return match.group(1), True
    return name, False

def load_csv_to_table(cursor, conn, csv_file, cols_info, table_name):
    """Cargar un archivo CSV en su tabla"""
    try:
        # Leer CSV con manejo de errores
        df = pd.read_csv(csv_file, sep='|', low_memory=False,
                        on_bad_lines='skip', encoding='utf-8')

        if df.empty:
            return 0, "Archivo vacio"

        # Normalizar nombres de columnas
        df.columns = [c.upper().strip() for c in df.columns]

        # Filtrar solo columnas que existen en la tabla
        valid_cols = [c for c in df.columns if c in cols_info]
        if not valid_cols:
            return None, f"No hay columnas coincidentes (CSV: {list(df.columns)[:5]})"

        df = df[valid_cols]

        # Preparar statement de insercion
        col_names = ", ".join([f'"{c}"' for c in valid_cols])
        placeholders = ", ".join([f":{i+1}" for i in range(len(valid_cols))])
        sql = f'INSERT INTO "{table_name}" ({col_names}) VALUES ({placeholders})'

        rows_inserted = 0
        errors = 0

        # Procesar en batches
        for i in range(0, len(df), BATCH_SIZE):
            batch = df.iloc[i:i+BATCH_SIZE]

            data = []
            for _, row in batch.iterrows():
                row_data = []
                for col in valid_cols:
                    val = row[col]
                    col_type = cols_info[col]['type']

                    if pd.isna(val):
                        row_data.append(None)
                    elif col_type in ('NUMBER', 'FLOAT'):
                        try:
                            row_data.append(float(val) if '.' in str(val) else int(val))
                        except:
                            row_data.append(None)
                    elif col_type == 'DATE' or 'TIMESTAMP' in col_type:
                        try:
                            if isinstance(val, str):
                                row_data.append(pd.to_datetime(val).to_pydatetime())
                            else:
                                row_data.append(val)
                        except:
                            row_data.append(None)
                    else:
                        row_data.append(str(val)[:4000] if val is not None else None)

                data.append(tuple(row_data))

            try:
                cursor.executemany(sql, data)
                rows_inserted += len(data)
            except oracledb.Error as e:
                # Insertar uno por uno
                for row in data:
                    try:
                        cursor.execute(sql, row)
                        rows_inserted += 1
                    except:
                        errors += 1

        conn.commit()
        return rows_inserted, f"OK ({errors} errores)" if errors else "OK"

    except Exception as e:
        return None, str(e)[:150]

def main():
    log("=" * 70)
    log("CONTINUACION DE CARGA DE DATOS - MAINTENIX")
    log("=" * 70)
    log("")

    # Conectar
    log(f"Conectando a {DB_DSN}...")
    conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    cursor = conn.cursor()
    log("[OK] Conectado")

    # Obtener tablas con datos existentes
    log("Verificando tablas con datos existentes...")
    tables_with_data = get_tables_with_data(cursor)
    log(f"[OK] {len(tables_with_data)} tablas ya tienen datos")
    log("")

    # Obtener estructura de todas las tablas
    log("Obteniendo estructura de tablas...")
    cursor.execute("SELECT table_name FROM user_tables ORDER BY table_name")
    all_tables = [row[0] for row in cursor.fetchall()]

    table_columns = {}
    for table in all_tables:
        table_columns[table] = get_table_columns(cursor, table)
    log(f"[OK] {len(all_tables)} tablas en esquema")
    log("")

    # Obtener archivos CSV
    csv_files = get_csv_files()
    log(f"Archivos CSV: {len(csv_files)}")

    # Agrupar archivos por tabla
    files_by_table = {}
    for f in csv_files:
        table_name, _ = get_table_name_from_file(f)
        if table_name.upper() not in files_by_table:
            files_by_table[table_name.upper()] = []
        files_by_table[table_name.upper()].append(f)

    log(f"Tablas unicas en CSV: {len(files_by_table)}")

    # Filtrar tablas pendientes
    pending_tables = {t: files for t, files in files_by_table.items()
                      if t not in tables_with_data and t in table_columns}

    log(f"Tablas pendientes de cargar: {len(pending_tables)}")
    log("")

    if not pending_tables:
        log("No hay tablas pendientes!")
        conn.close()
        return

    # Procesar tablas pendientes
    loaded = 0
    failed = 0
    total_rows = 0
    start_time = time.time()

    for i, (table_name, files) in enumerate(sorted(pending_tables.items())):
        cols_info = table_columns[table_name]
        table_rows = 0
        table_status = "OK"

        for csv_file in sorted(files):
            rows, status = load_csv_to_table(cursor, conn, csv_file, cols_info, table_name)

            if rows is None:
                table_status = f"FALLO: {status}"
            elif rows > 0:
                table_rows += rows

        if table_rows > 0:
            loaded += 1
            total_rows += table_rows
            log(f"  [{i+1}/{len(pending_tables)}] {table_name}: {table_rows:,} filas - {table_status}")
        elif "FALLO" in table_status:
            failed += 1
            log(f"  [{i+1}/{len(pending_tables)}] {table_name}: {table_status}")

        # Progreso cada 50 tablas
        if (i + 1) % 50 == 0:
            elapsed = time.time() - start_time
            log(f"  >>> Progreso: {loaded} cargadas, {total_rows:,} filas, {elapsed:.0f}s")

    elapsed = time.time() - start_time

    log("")
    log("=" * 70)
    log("RESUMEN")
    log("=" * 70)
    log(f"  Tablas procesadas: {len(pending_tables)}")
    log(f"  Cargadas exitosamente: {loaded}")
    log(f"  Fallidas: {failed}")
    log(f"  Total filas insertadas: {total_rows:,}")
    log(f"  Tiempo: {elapsed:.2f} segundos")
    log("")

    # Estado final
    tables_with_data_final = get_tables_with_data(cursor)
    log(f"ESTADO FINAL: {len(tables_with_data_final)} tablas con datos")

    conn.close()

if __name__ == "__main__":
    main()
