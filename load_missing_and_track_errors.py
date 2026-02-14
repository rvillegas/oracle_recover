#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Carga registros faltantes de todas las tablas y genera CSVs de errores
- Intenta cargar cada registro individualmente
- Ignora duplicados (ORA-00001)
- Guarda registros con otros errores en errors/TABLA.csv con columna ERROR
"""

import oracledb
import os
import csv
import re
from colors import Colors
from csv_utils import get_table_csv_files
import argparse

# Aumentar límite de tamaño de campo CSV (default: 131072)
csv.field_size_limit(10485760)  # 10 MB por campo

def clean_error_message(error_msg):
    """
    Limpia mensaje de error para CSV:
    - Remueve saltos de línea
    - Reemplaza múltiples espacios con uno solo
    - Hace el mensaje más legible en CSV
    """
    if not error_msg:
        return ""

    # Remover saltos de línea y tabs
    cleaned = error_msg.replace('\n', ' ').replace('\r', ' ').replace('\t', ' ')

    # Remover múltiples espacios
    cleaned = re.sub(r'\s+', ' ', cleaned)

    # Trim
    cleaned = cleaned.strip()

    return cleaned

# Configuración
DB_USER = "system"
DB_PASSWORD = "sara1daniel"
DB_DSN = "localhost:1521/MXI_VIVA"
CSV_DIR = "mxi_data"
ERROR_DIR = "errors"

# Crear directorio de errores si no existe
os.makedirs(ERROR_DIR, exist_ok=True)

def get_primary_key_columns(connection, table_name):
    """Obtiene las columnas de la clave primaria"""
    cursor = connection.cursor()
    cursor.execute(f"""
        SELECT cols.column_name
        FROM user_constraints cons
        JOIN user_cons_columns cols ON cons.constraint_name = cols.constraint_name
        WHERE cons.constraint_type = 'P'
        AND cons.table_name = '{table_name}'
        ORDER BY cols.position
    """)
    pk_columns = [row[0] for row in cursor.fetchall()]
    cursor.close()
    return pk_columns

def get_table_structure(connection, table_name):
    """Obtiene la estructura de la tabla"""
    cursor = connection.cursor()
    cursor.execute(f"""
        SELECT column_name, data_type
        FROM user_tab_columns
        WHERE table_name = '{table_name}'
        ORDER BY column_id
    """)
    columns = [(row[0], row[1]) for row in cursor.fetchall()]
    cursor.close()
    return columns

def record_exists(connection, table_name, pk_columns, row, col_mapping):
    """Verifica si un registro ya existe"""
    if not pk_columns:
        return False

    cursor = connection.cursor()
    where_parts = []
    values = []

    for pk_col in pk_columns:
        if pk_col in col_mapping:
            csv_index = col_mapping[pk_col]
            val = row[csv_index] if csv_index < len(row) else None
            val_stripped = val.strip() if val else None

            if val_stripped is None or val_stripped == '':
                cursor.close()
                return False

            where_parts.append(f"{pk_col} = :{len(values) + 1}")
            values.append(val_stripped)
        else:
            cursor.close()
            return False

    sql = f"SELECT 1 FROM {table_name} WHERE {' AND '.join(where_parts)}"

    try:
        cursor.execute(sql, values)
        exists = cursor.fetchone() is not None
        cursor.close()
        return exists
    except:
        cursor.close()
        return False

def insert_row(cursor, table_name, columns, row, col_mapping):
    """Intenta insertar un registro"""
    col_names = []
    placeholders = []
    values = []

    for i, (col_name, col_type) in enumerate(columns):
        if col_name in col_mapping:
            csv_index = col_mapping[col_name]
            val = row[csv_index] if csv_index < len(row) else ''
            val_stripped = val.strip() if val else None
            if val_stripped == '':
                val_stripped = None
        else:
            val_stripped = None

        values.append(val_stripped)
        col_names.append(col_name)

        if col_type == 'DATE':
            placeholders.append(f"TO_DATE(:{i+1}, 'YYYY-MM-DD HH24:MI:SS')")
        elif col_type.startswith('TIMESTAMP'):
            placeholders.append(f"TO_TIMESTAMP(:{i+1}, 'YYYY-MM-DD HH24:MI:SS.FF6')")
        else:
            placeholders.append(f":{i+1}")

    sql = f"INSERT INTO {table_name} ({', '.join(col_names)}) VALUES ({', '.join(placeholders)})"

    try:
        cursor.execute(sql, values)
        return True, None
    except oracledb.DatabaseError as e:
        error_obj, = e.args
        return False, f"ORA-{error_obj.code:05d}: {error_obj.message.strip()}"

def process_table(table_name, use_error_dir=False):
    """Procesa una tabla: carga registros faltantes y genera CSV de errores"""
    print()
    print(Colors.header("=" * 100))
    print(Colors.header(f"PROCESANDO: {table_name}"))
    print(Colors.header("=" * 100))

    # Determinar directorio de origen
    source_dir = ERROR_DIR if use_error_dir else CSV_DIR
    csv_files = get_table_csv_files(table_name, source_dir)

    if not csv_files:
        print(Colors.dim(f"Sin archivos CSV en {source_dir}/"))
        return

    print(Colors.info(f"Archivos CSV: {len(csv_files)} en {source_dir}/"))

    # Conectar a Oracle
    try:
        connection = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
        cursor = connection.cursor()
    except Exception as e:
        print(Colors.error(f"Error de conexión: {e}"))
        return

    # Obtener estructura y PK
    columns = get_table_structure(connection, table_name)
    pk_columns = get_primary_key_columns(connection, table_name)

    if pk_columns:
        print(Colors.dim(f"Clave primaria: {', '.join(pk_columns)}"))

    # Contadores
    total_rows = 0
    inserted = 0
    duplicates = 0
    errors = 0

    # Preparar archivo de errores
    error_csv_path = os.path.join(ERROR_DIR, f"{table_name}.csv")

    # Si estamos reintentando desde errors/, usar archivo temporal
    if use_error_dir:
        error_csv_temp_path = os.path.join(ERROR_DIR, f"{table_name}_TEMP.csv")
    else:
        error_csv_temp_path = error_csv_path

    error_file = None
    error_writer = None

    # Procesar cada CSV
    for csv_file in csv_files:
        print(Colors.dim(f"  Procesando: {os.path.basename(csv_file)}"))

        with open(csv_file, 'r', encoding='utf-8', errors='ignore') as f:
            reader = csv.reader(f, delimiter='|')
            csv_header = next(reader)

            # Crear mapeo
            col_mapping = {col_name.strip(): i for i, col_name in enumerate(csv_header)}

            # Si es archivo de errores, tiene columna ERROR adicional - removerla del mapeo
            if 'ERROR' in col_mapping:
                error_col_idx = col_mapping['ERROR']
                del col_mapping['ERROR']
                print(Colors.dim(f"    Archivo de errores detectado (columna ERROR encontrada)"))
            else:
                error_col_idx = None

            for row in reader:
                total_rows += 1

                # Verificar si ya existe
                if pk_columns and record_exists(connection, table_name, pk_columns, row, col_mapping):
                    duplicates += 1
                    continue

                # Intentar insertar
                success, error_msg = insert_row(cursor, table_name, columns, row, col_mapping)

                if success:
                    inserted += 1
                    connection.commit()
                else:
                    connection.rollback()

                    # Verificar si es error de duplicado
                    if 'ORA-00001' in error_msg:
                        duplicates += 1
                    else:
                        # Error real - guardar en CSV de errores
                        errors += 1

                        # Abrir archivo de errores si es la primera vez
                        if error_file is None:
                            error_file = open(error_csv_temp_path, 'w', encoding='utf-8', newline='')
                            error_writer = csv.writer(error_file, delimiter='|')
                            # Escribir header con columna ERROR adicional
                            error_header = csv_header.copy()
                            if error_col_idx is not None:
                                # Ya tiene columna ERROR, mantenerla
                                pass
                            else:
                                # Agregar columna ERROR al final
                                error_header.append('ERROR')
                            error_writer.writerow(error_header)

                        # Escribir registro con error (limpiar mensaje)
                        cleaned_error = clean_error_message(error_msg)
                        error_row = row.copy()

                        if error_col_idx is not None:
                            # Ya tiene columna ERROR - actualizar mensaje
                            # Extender la fila si es necesario para llegar al índice ERROR
                            while len(error_row) <= error_col_idx:
                                error_row.append('')
                            error_row[error_col_idx] = cleaned_error
                        else:
                            # Agregar columna ERROR al final
                            error_row.append(cleaned_error)
                        error_writer.writerow(error_row)

                # Progreso cada 1000 registros
                if total_rows % 1000 == 0:
                    print(Colors.dim(f"    Procesados: {total_rows:,} (Insertados: {inserted:,}, Duplicados: {duplicates:,}, Errores: {errors:,})"))

    # Cerrar archivo de errores
    if error_file:
        error_file.close()

        # Si estábamos usando archivo temporal (--from-errors), reemplazar el original
        if use_error_dir and error_csv_temp_path != error_csv_path:
            if os.path.exists(error_csv_temp_path):
                # Reemplazar archivo original con el temporal
                if os.path.exists(error_csv_path):
                    os.remove(error_csv_path)
                os.rename(error_csv_temp_path, error_csv_path)
                print(Colors.warning(f"  Archivo de errores actualizado: {error_csv_path}"))
            else:
                print(Colors.warning(f"  Archivo de errores creado: {error_csv_path}"))
        else:
            print(Colors.warning(f"  Archivo de errores creado: {error_csv_path}"))

    # Si estábamos en modo --from-errors pero no hubo nuevos errores, eliminar archivo original
    elif use_error_dir and errors == 0 and os.path.exists(error_csv_path):
        os.remove(error_csv_path)
        print(Colors.success(f"  [OK] No quedan errores - archivo eliminado: {error_csv_path}"))

    # Cerrar conexión
    cursor.close()
    connection.close()

    # Resumen
    print()
    print(Colors.bold("RESUMEN:"))
    print(f"  Total procesados:    {total_rows:>10,}")
    print(f"  Insertados:          {Colors.success(f'{inserted:>10,}')}")
    print(f"  Ya existentes:       {Colors.dim(f'{duplicates:>10,}')}")
    print(f"  Errores guardados:   {Colors.error(f'{errors:>10,}')}")

    if errors > 0:
        print()
        print(Colors.info(f"  Los {errors:,} registros con errores se guardaron en:"))
        print(f"    {error_csv_path}")
        print(Colors.dim(f"  Para reintentarlos después, usa: --from-errors"))

def get_all_tables():
    """Obtiene todas las tablas del directorio mxi_data"""
    tables = set()

    if os.path.exists(CSV_DIR):
        for filename in os.listdir(CSV_DIR):
            if filename.endswith('.csv'):
                # Extraer nombre de tabla
                if '_' in filename and filename.split('_')[-1].replace('.csv', '').isdigit():
                    # Es TABLA_N.csv
                    table_name = '_'.join(filename.split('_')[:-1])
                else:
                    # Es TABLA.csv
                    table_name = filename.replace('.csv', '')
                tables.add(table_name.upper())

    return sorted(tables)

def read_table_list_from_file(filepath):
    """Lee una lista de tablas desde un archivo de texto"""
    tables = []
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                # Remover espacios y comentarios
                line = line.strip()
                if line and not line.startswith('#'):
                    # Extraer solo el nombre de tabla (primer campo)
                    table_name = line.split()[0].upper()
                    tables.append(table_name)
        return tables
    except FileNotFoundError:
        print(Colors.error(f"Error: No se encontró el archivo {filepath}"))
        return []
    except Exception as e:
        print(Colors.error(f"Error al leer el archivo {filepath}: {e}"))
        return []

def main():
    parser = argparse.ArgumentParser(
        description='Carga registros faltantes y genera CSVs de errores para reintentos'
    )
    parser.add_argument('table_name', nargs='?', help='Nombre de tabla específica (opcional)')
    parser.add_argument('--from-errors', action='store_true',
                       help='Usar archivos de errors/ en lugar de mxi_data/')
    parser.add_argument('--all', action='store_true',
                       help='Procesar todas las tablas')
    parser.add_argument('--list', type=str, metavar='FILE',
                       help='Procesar tablas listadas en un archivo de texto')

    args = parser.parse_args()

    print(Colors.header("=" * 100))
    print(Colors.header("CARGA DE REGISTROS FALTANTES CON TRACKING DE ERRORES"))
    print(Colors.header("=" * 100))
    print()

    if args.from_errors:
        print(Colors.warning("Modo: Reintentar desde archivos de errores (errors/)"))
    else:
        print(Colors.info("Modo: Cargar desde archivos originales (mxi_data/)"))
    print()

    if args.list:
        # Procesar tablas desde archivo
        tables = read_table_list_from_file(args.list)
        if not tables:
            return

        print(Colors.info(f"Procesando {len(tables)} tablas desde {args.list}..."))
        print()

        for i, table in enumerate(tables, 1):
            print(Colors.bold(f"[{i}/{len(tables)}] {table}"))
            process_table(table, use_error_dir=args.from_errors)

        print()
        print(Colors.header("=" * 100))
        print(Colors.success("PROCESO COMPLETO"))
        print(Colors.header("=" * 100))

    elif args.all:
        # Procesar todas las tablas
        tables = get_all_tables()
        print(Colors.info(f"Procesando {len(tables)} tablas..."))
        print()

        for i, table in enumerate(tables, 1):
            print(Colors.bold(f"[{i}/{len(tables)}] {table}"))
            process_table(table, use_error_dir=args.from_errors)

        print()
        print(Colors.header("=" * 100))
        print(Colors.success("PROCESO COMPLETO"))
        print(Colors.header("=" * 100))

    elif args.table_name:
        # Procesar una tabla específica
        process_table(args.table_name.upper(), use_error_dir=args.from_errors)
    else:
        parser.print_help()
        print()
        print(Colors.info("Ejemplos de uso:"))
        print("  python load_missing_and_track_errors.py INV_INV")
        print("  python load_missing_and_track_errors.py EVT_EVENT --from-errors")
        print("  python load_missing_and_track_errors.py --all")
        print("  python load_missing_and_track_errors.py --list mytables.txt")
        print("  python load_missing_and_track_errors.py --list mytables.txt --from-errors")

if __name__ == "__main__":
    main()
