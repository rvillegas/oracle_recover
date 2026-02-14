#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Genera archivos .ctl para SQL*Loader usando el header del CSV
Esto permite que el orden de columnas en el CSV sea diferente al de la tabla Oracle
"""

import oracledb
import csv
import os
import glob
from colors import Colors

# Configuración
DB_USER = "system"
DB_PASSWORD = "sara1daniel"
DB_DSN = "localhost:1521/MXI_VIVA"

CSV_DIR = "mxi_data"
CTL_DIR = "data_load_scripts"

def get_table_structure(connection, table_name):
    """Obtiene la estructura de la tabla desde Oracle"""
    cursor = connection.cursor()

    cursor.execute(f"""
        SELECT column_name, data_type, data_length, nullable
        FROM user_tab_columns
        WHERE table_name = '{table_name}'
        ORDER BY column_id
    """)

    columns = {}
    for row in cursor.fetchall():
        columns[row[0]] = {
            'type': row[1],
            'length': row[2],
            'nullable': row[3]
        }

    cursor.close()
    return columns

def generate_ctl(table_name, csv_file, table_columns):
    """Genera archivo .ctl basado en el header del CSV"""

    # Leer header del CSV
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.reader(f, delimiter='|')
        csv_header = next(reader)

    # Limpiar nombres de columnas
    csv_header = [col.strip() for col in csv_header]

    # Generar archivo .ctl
    ctl_content = f"""-- SQL*Loader Control File para {table_name}
-- Generado automáticamente desde el header del CSV
-- CSV: {os.path.basename(csv_file)}

LOAD DATA
INFILE 'DATA_PLACEHOLDER'
BADFILE '{table_name}.bad'
DISCARDFILE '{table_name}.dsc'
APPEND
INTO TABLE {table_name}
FIELDS TERMINATED BY '|'
OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
"""

    # Agregar columnas según el orden del CSV
    for i, csv_col in enumerate(csv_header):
        if csv_col not in table_columns:
            print(Colors.warning(f"    [!] Columna '{csv_col}' del CSV no existe en tabla - ignorando"))
            continue

        col_info = table_columns[csv_col]

        # Formato especial para VARCHAR2/CHAR (limitar a longitud de columna)
        if col_info['type'] in ('VARCHAR2', 'CHAR'):
            line = f'    {csv_col} CHAR(4000) "SUBSTR(:{csv_col}, 1, {col_info["length"]})"'
        # Formato especial para DATE
        elif col_info['type'] == 'DATE':
            line = f'    {csv_col} DATE "YYYY-MM-DD HH24:MI:SS"'
        # Formato especial para RAW
        elif col_info['type'] == 'RAW':
            line = f'    {csv_col} CHAR(32) "HEXTORAW(:{csv_col})"'
        else:
            line = f'    {csv_col}'

        # Agregar coma si no es el último
        if i < len(csv_header) - 1:
            line += ','

        ctl_content += line + '\n'

    ctl_content += ")\n"

    return ctl_content

def process_table(table_name, connection):
    """Procesa una tabla: encuentra CSV y genera .ctl"""

    # Buscar CSV
    csv_files = []

    # Patrón 1: TABLE.csv
    csv_pattern1 = os.path.join(CSV_DIR, f"{table_name}.csv")
    if os.path.exists(csv_pattern1):
        csv_files.append(csv_pattern1)

    # Patrón 2: TABLE_*.csv (solo el primero para obtener el header)
    csv_pattern2 = os.path.join(CSV_DIR, f"{table_name}_*.csv")
    csv_files_wildcard = glob.glob(csv_pattern2)
    if csv_files_wildcard and not csv_files:
        csv_files.append(csv_files_wildcard[0])

    if not csv_files:
        return False, "No CSV found"

    # Obtener estructura de la tabla
    table_columns = get_table_structure(connection, table_name)

    if not table_columns:
        return False, "Table not found in database"

    # Generar .ctl
    try:
        ctl_content = generate_ctl(table_name, csv_files[0], table_columns)

        # Guardar archivo
        ctl_file = os.path.join(CTL_DIR, f"{table_name}.ctl")
        with open(ctl_file, 'w', encoding='utf-8') as f:
            f.write(ctl_content)

        return True, ctl_file

    except Exception as e:
        return False, str(e)

# Lista de tablas problemáticas que necesitan .ctl regenerado
TABLES_TO_REGENERATE = [
    'INV_INV',
    'EVT_INV',
    'EVT_INV_USAGE',
    'INV_CURR_USAGE',
]

if __name__ == "__main__":
    print(Colors.header("=" * 120))
    print(Colors.header("GENERAR ARCHIVOS .CTL DESDE HEADERS DE CSV"))
    print(Colors.header("=" * 120))
    print()

    # Conectar a Oracle
    print(Colors.info("Conectando a Oracle..."))
    connection = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    print(Colors.success("[OK] Conectado"))
    print()

    # Procesar cada tabla
    success_count = 0
    error_count = 0

    for table_name in TABLES_TO_REGENERATE:
        print(f"Procesando: {table_name}")

        success, result = process_table(table_name, connection)

        if success:
            print(Colors.success(f"  [OK] Generado: {result}"))
            success_count += 1
        else:
            print(Colors.error(f"  [ERROR] {result}"))
            error_count += 1

        print()

    connection.close()

    # Resumen
    print(Colors.header("=" * 120))
    print(Colors.header("RESUMEN"))
    print(Colors.header("=" * 120))
    print()
    print(f"Archivos .ctl generados:  {Colors.success(str(success_count))}")
    print(f"Errores:                  {Colors.error(str(error_count))}")
    print()

    if success_count > 0:
        print(Colors.success("[OK] Archivos .ctl regenerados exitosamente"))
        print()
        print("Ahora los archivos .ctl usan el header del CSV para mapear columnas.")
        print("Esto permite que el orden de columnas en el CSV sea diferente al de la tabla Oracle.")
        print()
