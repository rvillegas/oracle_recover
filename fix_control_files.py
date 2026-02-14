#!/usr/bin/env python3
"""
Script para regenerar control files con el orden correcto de columnas
basado en los headers de los archivos CSV
"""

import os
import csv
import re
from collections import defaultdict

def read_csv_headers(csv_file):
    """Lee los headers de un archivo CSV"""
    try:
        with open(csv_file, 'r', encoding='utf-8', errors='ignore') as f:
            # Leer primera línea
            first_line = f.readline().strip()
            headers = [h.strip() for h in first_line.split('|')]
            return headers
    except Exception as e:
        print(f"  Error leyendo {csv_file}: {e}")
        return None

def get_column_definition(col_name, col_type, col_size):
    """Genera la definición de columna para el control file"""
    col_upper = col_name.upper()

    # Columnas RAW usan HEXTORAW
    if col_type == 'RAW':
        return f'    {col_upper} "HEXTORAW(:{col_upper})"'

    # Columnas DATE
    elif col_type in ['DATE', 'TIMESTAMP']:
        # Manejar fechas vacías o inválidas con NULLIF
        return f'    {col_upper} DATE "YYYY-MM-DD HH24:MI:SS" NULLIF {col_upper}=BLANKS'

    # Columnas CLOB/BLOB
    elif col_type in ['CLOB', 'BLOB']:
        try:
            max_size = int(col_size)
            if max_size > 255:
                return f'    {col_upper} CHAR({max_size}) "SUBSTR(:{col_upper}, 1, {max_size})"'
            else:
                return f'    {col_upper} CHAR({max_size})'
        except (ValueError, TypeError):
            return f'    {col_upper} CHAR(4000)'

    # Columnas VARCHAR2/CHAR - agregar SUBSTR si tiene tamaño definido
    elif col_type in ['VARCHAR2', 'CHAR', 'NVARCHAR2', 'NCHAR']:
        try:
            max_size = int(col_size)
            if max_size > 0:
                # Para columnas grandes (>255), especificar CHAR(size) para que SQL*Loader las maneje
                # Y también agregar SUBSTR para truncar si es necesario
                if max_size > 255:
                    return f'    {col_upper} CHAR({max_size}) "SUBSTR(:{col_upper}, 1, {max_size})"'
                else:
                    return f'    {col_upper} "SUBSTR(:{col_upper}, 1, {max_size})"'
            else:
                return f'    {col_upper}'
        except (ValueError, TypeError):
            return f'    {col_upper}'

    # Columnas NUMBER - validar que sea numérico
    elif col_type in ['NUMBER', 'FLOAT', 'BINARY_FLOAT', 'BINARY_DOUBLE']:
        # Para números, podemos agregar validación pero por ahora solo retornamos
        return f'    {col_upper}'

    # Columnas normales
    else:
        return f'    {col_upper}'

def load_table_metadata():
    """Carga metadatos de tablas desde el CSV original"""
    metadata = defaultdict(lambda: defaultdict(dict))

    csv_file = 'mxi_tables_fields.csv'
    if not os.path.exists(csv_file):
        print(f"ERROR: No se encontró {csv_file}")
        return metadata

    print(f"Cargando metadatos desde {csv_file}...")

    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            table = row['TABLE_NAME'].upper()
            field = row['COLUMN_NAME'].upper()
            metadata[table][field] = {
                'type': row['DATA_TYPE'],
                'size': row.get('DATA_LENGTH', ''),
                'nullable': row.get('NULLABLE', 'Y')
            }

    print(f"  Metadatos cargados para {len(metadata)} tablas")
    return metadata

def regenerate_control_file(ctl_file, csv_headers, table_metadata):
    """Regenera un control file con el orden correcto"""

    # Leer el archivo actual para obtener el nombre de la tabla
    with open(ctl_file, 'r', encoding='utf-8') as f:
        content = f.read()

    # Extraer nombre de tabla
    match = re.search(r'INTO TABLE (\w+)', content)
    if not match:
        return False

    table_name = match.group(1).upper()

    # Generar nuevo contenido
    new_content = f"""-- SQL*Loader Control File para {table_name}
-- REGENERADO: Orden de columnas corregido según CSV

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

    # Generar definiciones de columnas en el orden del CSV
    column_defs = []
    for col_name in csv_headers:
        col_upper = col_name.upper()

        # Obtener metadatos de la columna
        if col_upper in table_metadata[table_name]:
            col_info = table_metadata[table_name][col_upper]
            col_def = get_column_definition(col_upper, col_info['type'], col_info['size'])
        else:
            # Columna sin metadatos, usar definición simple
            col_def = f'    {col_upper}'

        column_defs.append(col_def)

    new_content += ',\n'.join(column_defs)
    new_content += '\n)\n'

    # Escribir nuevo archivo
    with open(ctl_file, 'w', encoding='utf-8') as f:
        f.write(new_content)

    return True

def main():
    """Función principal"""

    print("=" * 80)
    print("REGENERACIÓN DE CONTROL FILES CON ORDEN CORRECTO")
    print("=" * 80)
    print()

    # Cargar metadatos de tablas
    table_metadata = load_table_metadata()

    # Directorio de trabajo
    ctl_dir = 'data_load_scripts'
    csv_dir = 'mxi_data'

    if not os.path.exists(ctl_dir):
        print(f"ERROR: Directorio {ctl_dir} no existe")
        return

    if not os.path.exists(csv_dir):
        print(f"ERROR: Directorio {csv_dir} no existe")
        return

    # Obtener lista de archivos CSV y sus tablas correspondientes
    csv_files = defaultdict(list)
    for filename in os.listdir(csv_dir):
        if filename.endswith('.csv'):
            # Intentar determinar nombre de tabla
            # El primer segmento antes del primer underscore suele ser el prefijo
            table_name = filename[:-4].upper()  # Quitar .csv
            csv_files[table_name].append(os.path.join(csv_dir, filename))

    print(f"Archivos CSV encontrados: {sum(len(v) for v in csv_files.values())}")
    print(f"Tablas únicas: {len(csv_files)}")
    print()

    # Procesar cada control file
    fixed_count = 0
    error_count = 0

    for ctl_filename in sorted(os.listdir(ctl_dir)):
        if not ctl_filename.endswith('.ctl'):
            continue

        ctl_file = os.path.join(ctl_dir, ctl_filename)
        table_name = ctl_filename[:-4].upper()  # Quitar .ctl

        # Buscar CSV correspondiente por nombre exacto
        csv_file = os.path.join(csv_dir, f"{table_name}.csv")

        if not os.path.exists(csv_file):
            # Intentar buscar variantes
            possible_files = [
                os.path.join(csv_dir, f) for f in os.listdir(csv_dir)
                if f.upper().startswith(table_name) and f.endswith('.csv')
            ]
            if possible_files:
                csv_file = possible_files[0]
            else:
                print(f"ADVERTENCIA: No se encontró CSV para {ctl_filename}")
                continue
        headers = read_csv_headers(csv_file)

        if not headers:
            error_count += 1
            continue

        # Regenerar control file
        if regenerate_control_file(ctl_file, headers, table_metadata):
            fixed_count += 1
            if fixed_count % 50 == 0:
                print(f"  Procesados {fixed_count} archivos...")
        else:
            error_count += 1
            print(f"  ERROR: No se pudo regenerar {ctl_filename}")

    print()
    print("=" * 80)
    print("RESUMEN")
    print("=" * 80)
    print(f"Control files regenerados: {fixed_count}")
    print(f"Errores: {error_count}")
    print()
    print("Los archivos .ctl han sido actualizados con el orden correcto de columnas")

if __name__ == "__main__":
    main()
