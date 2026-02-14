#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Script para cargar datos en la base de datos MAINTENIX
Lee los archivos CSV de mxi_data/ y los carga en las tablas correspondientes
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
BATCH_SIZE = 1000  # Filas por batch de insercion
LOG_FILE = "data_load.log"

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
    # pero mantener tablas que naturalmente tienen numeros
    match = re.match(r'^(.+?)_(\d+)$', name)
    if match:
        base_name = match.group(1)
        # Verificar si es un archivo parcial (tabla grande dividida)
        return base_name, True
    return name, False

def load_csv_to_table(cursor, conn, csv_file, table_columns):
    """Cargar un archivo CSV en su tabla correspondiente"""
    table_name, is_partial = get_table_name_from_file(csv_file)

    if table_name.upper() not in table_columns:
        return None, f"Tabla {table_name} no existe"

    cols_info = table_columns[table_name.upper()]

    try:
        # Leer CSV (delimitador |)
        df = pd.read_csv(csv_file, sep='|', low_memory=False, on_bad_lines='skip')

        if df.empty:
            return 0, "Archivo vacio"

        # Filtrar solo columnas que existen en la tabla
        valid_cols = [c for c in df.columns if c.upper() in cols_info]
        if not valid_cols:
            return None, "No hay columnas coincidentes"

        df = df[valid_cols]

        # Preparar statement de insercion
        col_names = ", ".join(valid_cols)
        placeholders = ", ".join([f":{i+1}" for i in range(len(valid_cols))])
        sql = f"INSERT INTO {table_name} ({col_names}) VALUES ({placeholders})"

        # Procesar datos para Oracle
        rows_inserted = 0
        errors = 0

        for i in range(0, len(df), BATCH_SIZE):
            batch = df.iloc[i:i+BATCH_SIZE]

            # Convertir batch a lista de tuplas
            data = []
            for _, row in batch.iterrows():
                row_data = []
                for col in valid_cols:
                    val = row[col]
                    col_type = cols_info[col.upper()]['type']

                    # Convertir NaN a None
                    if pd.isna(val):
                        row_data.append(None)
                    elif col_type in ('NUMBER', 'FLOAT'):
                        try:
                            row_data.append(float(val) if '.' in str(val) else int(val))
                        except:
                            row_data.append(None)
                    elif col_type == 'DATE' or 'TIMESTAMP' in col_type:
                        try:
                            # Intentar parsear fecha
                            if isinstance(val, str):
                                row_data.append(pd.to_datetime(val).to_pydatetime())
                            else:
                                row_data.append(val)
                        except:
                            row_data.append(None)
                    else:
                        row_data.append(str(val) if val is not None else None)

                data.append(tuple(row_data))

            # Insertar batch
            try:
                cursor.executemany(sql, data)
                rows_inserted += len(data)
            except oracledb.Error as e:
                # Intentar insertar uno por uno para identificar errores
                for row in data:
                    try:
                        cursor.execute(sql, row)
                        rows_inserted += 1
                    except:
                        errors += 1

        conn.commit()
        return rows_inserted, f"OK ({errors} errores)" if errors else "OK"

    except Exception as e:
        return None, str(e)[:100]

def main():
    # Limpiar log
    with open(LOG_FILE, 'w', encoding='utf-8') as f:
        f.write("")

    log("=" * 70)
    log("CARGA DE DATOS - MAINTENIX")
    log("=" * 70)
    log("")

    # Conectar
    log(f"Conectando a {DB_DSN} como {DB_USER}...")
    conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    cursor = conn.cursor()
    log("[OK] Conectado")
    log("")

    # Obtener todas las tablas y sus columnas
    log("Obteniendo estructura de tablas...")
    cursor.execute("SELECT table_name FROM user_tables ORDER BY table_name")
    tables = [row[0] for row in cursor.fetchall()]
    log(f"[OK] {len(tables)} tablas encontradas")

    # Obtener columnas de cada tabla
    table_columns = {}
    for table in tables:
        table_columns[table] = get_table_columns(cursor, table)
    log(f"[OK] Columnas obtenidas")
    log("")

    # Obtener archivos CSV
    csv_files = get_csv_files()
    log(f"Archivos CSV encontrados: {len(csv_files)}")
    log("")

    # Procesar cada archivo
    loaded = 0
    skipped = 0
    failed = 0
    total_rows = 0

    start_time = time.time()

    for i, csv_file in enumerate(csv_files):
        filename = os.path.basename(csv_file)
        table_name, _ = get_table_name_from_file(csv_file)

        rows, status = load_csv_to_table(cursor, conn, csv_file, table_columns)

        if rows is None:
            failed += 1
            log(f"  [{i+1}/{len(csv_files)}] {filename}: FALLO - {status}")
        elif rows == 0:
            skipped += 1
            # No loguear archivos vacios
        else:
            loaded += 1
            total_rows += rows
            if (i + 1) % 50 == 0:
                log(f"  [{i+1}/{len(csv_files)}] Progreso: {loaded} cargados, {total_rows:,} filas")

    elapsed = time.time() - start_time

    log("")
    log("=" * 70)
    log("RESUMEN")
    log("=" * 70)
    log(f"  Archivos procesados: {len(csv_files)}")
    log(f"  Cargados exitosamente: {loaded}")
    log(f"  Saltados (vacios): {skipped}")
    log(f"  Fallidos: {failed}")
    log(f"  Total filas insertadas: {total_rows:,}")
    log(f"  Tiempo total: {elapsed:.2f} segundos")
    log("")

    conn.close()

if __name__ == "__main__":
    main()
