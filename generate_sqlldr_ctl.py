#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Genera archivos de control (.ctl) para SQL*Loader
para cargar los datos de mxi_data/ a MAINTENIX
"""

import oracledb
import pandas as pd
import os
import glob
import re

# Configuracion
DB_USER = "C##MAINTENIX"
DB_PASSWORD = "Maintenix2024"
DB_DSN = "localhost:1521/MXI_VIVA"
MXI_DATA_DIR = "mxi_data"
OUTPUT_DIR = "data_load_scripts"

# Tablas a ignorar
IGNORE_PREFIXES = ('OPR_', 'LDR_')

def get_table_columns(cursor, table_name):
    """Obtener columnas de una tabla con sus tipos"""
    cursor.execute("""
        SELECT column_name, data_type, data_length, data_precision, data_scale
        FROM user_tab_columns
        WHERE table_name = :tname
        ORDER BY column_id
    """, {'tname': table_name.upper()})
    return [(row[0], row[1], row[2], row[3], row[4]) for row in cursor.fetchall()]

def get_csv_columns(csv_file):
    """Obtener columnas del archivo CSV"""
    df = pd.read_csv(csv_file, sep='|', nrows=0)
    return [c.upper().strip() for c in df.columns]

def get_table_name_from_file(filename):
    """Extraer nombre de tabla del archivo CSV"""
    basename = os.path.basename(filename)
    name = os.path.splitext(basename)[0]
    match = re.match(r'^(.+?)_(\d+)$', name)
    if match:
        return match.group(1).upper()
    return name.upper()

def generate_ctl_file(table_name, csv_file, db_columns, output_dir):
    """Generar archivo de control SQL*Loader"""
    # Obtener columnas del CSV
    csv_columns = get_csv_columns(csv_file)

    # Mapear columnas CSV a columnas DB
    db_col_dict = {col[0]: col for col in db_columns}

    # Solo usar columnas que existen en ambos
    valid_columns = [c for c in csv_columns if c in db_col_dict]

    if not valid_columns:
        return None

    # Generar archivo de control
    ctl_content = f"""-- Control file for {table_name}
-- Generated automatically
OPTIONS (SKIP=1, DIRECT=TRUE, ERRORS=1000, ROWS=10000)
LOAD DATA
CHARACTERSET UTF8
INFILE '{os.path.abspath(csv_file)}'
APPEND
INTO TABLE {table_name}
FIELDS TERMINATED BY '|'
OPTIONALLY ENCLOSED BY '"'
TRAILING NULLCOLS
(
"""
    # Agregar definicion de columnas
    col_defs = []
    for col in valid_columns:
        col_info = db_col_dict[col]
        col_name = col_info[0]
        col_type = col_info[1]
        col_length = col_info[2]

        if col_type == 'DATE':
            col_defs.append(f'    "{col_name}" DATE "YYYY-MM-DD HH24:MI:SS"')
        elif 'TIMESTAMP' in col_type:
            col_defs.append(f'    "{col_name}" TIMESTAMP "YYYY-MM-DD HH24:MI:SS"')
        elif col_type in ('CLOB', 'LONG'):
            col_defs.append(f'    "{col_name}" CHAR(1000000)')
        elif col_type == 'NUMBER':
            col_defs.append(f'    "{col_name}"')
        elif col_type in ('VARCHAR2', 'CHAR', 'NVARCHAR2'):
            # Usar longitud maxima para evitar truncamiento
            length = max(col_length or 4000, 4000)
            col_defs.append(f'    "{col_name}" CHAR({length})')
        else:
            col_defs.append(f'    "{col_name}"')

    ctl_content += ",\n".join(col_defs)
    ctl_content += "\n)\n"

    # Guardar archivo
    ctl_file = os.path.join(output_dir, f"{table_name}.ctl")
    with open(ctl_file, 'w', encoding='utf-8') as f:
        f.write(ctl_content)

    return ctl_file

def main():
    print("=" * 70)
    print("GENERADOR DE ARCHIVOS SQL*LOADER")
    print("=" * 70)
    print()

    # Crear directorio de salida
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Conectar a la base de datos
    print(f"Conectando a {DB_DSN}...")
    conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    cursor = conn.cursor()
    print("[OK] Conectado")
    print()

    # Obtener tablas con datos existentes (para saltarlas)
    print("Verificando tablas con datos...")
    cursor.execute("SELECT table_name FROM user_tables")
    all_tables = set(r[0] for r in cursor.fetchall())

    tables_with_data = set()
    for t in all_tables:
        try:
            cursor.execute(f'SELECT 1 FROM "{t}" WHERE ROWNUM = 1')
            if cursor.fetchone():
                tables_with_data.add(t)
        except:
            pass
    print(f"[OK] {len(tables_with_data)} tablas ya tienen datos")
    print()

    # Obtener archivos CSV
    csv_files = glob.glob(os.path.join(MXI_DATA_DIR, "*.csv"))

    # Agrupar por tabla
    files_by_table = {}
    for f in csv_files:
        bn = os.path.basename(f).upper()
        if any(bn.startswith(prefix) for prefix in IGNORE_PREFIXES):
            continue
        table_name = get_table_name_from_file(f)
        if table_name not in files_by_table:
            files_by_table[table_name] = []
        files_by_table[table_name].append(f)

    print(f"Archivos CSV: {len(csv_files)}")
    print(f"Tablas unicas (sin OPR/LDR): {len(files_by_table)}")

    # Filtrar tablas pendientes
    pending = {t: files for t, files in files_by_table.items()
               if t not in tables_with_data and t in all_tables}

    print(f"Tablas pendientes: {len(pending)}")
    print()

    # Generar archivos de control
    print("Generando archivos de control...")
    generated = 0
    skipped = 0

    # Generar script batch
    batch_lines = ['@echo off', 'setlocal', '',
                   f'set ORACLE_USER={DB_USER}',
                   f'set ORACLE_PASS={DB_PASSWORD}',
                   f'set ORACLE_DSN={DB_DSN}',
                   '']

    for table_name, files in sorted(pending.items()):
        # Obtener columnas de la tabla
        db_columns = get_table_columns(cursor, table_name)
        if not db_columns:
            skipped += 1
            continue

        # Usar el primer archivo (o el unico)
        csv_file = sorted(files)[0]

        try:
            ctl_file = generate_ctl_file(table_name, csv_file, db_columns, OUTPUT_DIR)
            if ctl_file:
                generated += 1

                # Agregar comando al batch
                ctl_basename = os.path.basename(ctl_file)
                log_file = f"{table_name}.log"
                bad_file = f"{table_name}.bad"

                batch_lines.append(f'echo Cargando {table_name}...')
                batch_lines.append(
                    f'sqlldr %ORACLE_USER%/%ORACLE_PASS%@%ORACLE_DSN% '
                    f'control="{ctl_basename}" log="{log_file}" bad="{bad_file}" '
                    f'direct=true rows=10000 errors=1000'
                )
                batch_lines.append('')

                # Si hay multiples archivos para la misma tabla
                for extra_file in sorted(files)[1:]:
                    # Crear CTL adicional
                    idx = files.index(extra_file) + 1
                    extra_ctl = generate_ctl_file(f"{table_name}_{idx}", extra_file, db_columns, OUTPUT_DIR)
                    if extra_ctl:
                        ctl_basename = os.path.basename(extra_ctl)
                        batch_lines.append(f'echo Cargando {table_name} (parte {idx})...')
                        batch_lines.append(
                            f'sqlldr %ORACLE_USER%/%ORACLE_PASS%@%ORACLE_DSN% '
                            f'control="{ctl_basename}" log="{table_name}_{idx}.log" bad="{table_name}_{idx}.bad" '
                            f'direct=true rows=10000 errors=1000'
                        )
                        batch_lines.append('')

        except Exception as e:
            print(f"  Error en {table_name}: {e}")
            skipped += 1

    batch_lines.append('echo.')
    batch_lines.append('echo Carga completada!')
    batch_lines.append('pause')

    # Guardar script batch
    batch_file = os.path.join(OUTPUT_DIR, "load_all_data.bat")
    with open(batch_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(batch_lines))

    conn.close()

    print()
    print("=" * 70)
    print("RESUMEN")
    print("=" * 70)
    print(f"  Archivos CTL generados: {generated}")
    print(f"  Tablas saltadas: {skipped}")
    print(f"  Directorio: {OUTPUT_DIR}/")
    print()
    print(f"Para ejecutar la carga:")
    print(f"  cd {OUTPUT_DIR}")
    print(f"  load_all_data.bat")
    print()

if __name__ == "__main__":
    main()
