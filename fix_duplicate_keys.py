#!/usr/bin/env python3
"""
Solución para errores ORA-00001 (primary key duplicada)
y ORA-01400 (NOT NULL constraint)

Estrategia:
1. ORA-00001: Datos ya existen, usar UPDATE en lugar de INSERT
2. ORA-01400: CSV tiene NULLs en columnas requeridas, necesita limpieza
"""

import os
import glob
import re
from colors import Colors

# Tablas con errores ORA-00001 (duplicados)
DUPLICATE_KEY_TABLES = {
    'INV_INV': {'ora00001': 133719, 'ora01400': 35459},
    'INV_LOC_STOCK': {'ora00001': 2976, 'ora01400': 0},
    'MAINT_PRGM_TASK': {'ora00001': 7362, 'ora01400': 0},
    'MIM_PART_NUMDATA': {'ora00001': 13264, 'ora01400': 0},
    'INV_CURR_USAGE': {'ora00001': 136348, 'ora01400': 0},
    'EVT_INV_USAGE': {'ora00001': 214937, 'ora01400': 0},
    'EVT_SCHED_DEAD': {'ora00001': 44759, 'ora01400': 0},
    'INV_LOC_BIN': {'ora00001': 17071, 'ora01400': 0}
}

def analyze_bad_records(table_name):
    """Analiza los registros rechazados en el archivo .bad"""

    bad_files = glob.glob(f'data_load_logs/{table_name}*.bad')
    if not bad_files:
        return None

    bad_file = bad_files[0]

    try:
        with open(bad_file, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()

        return {
            'file': bad_file,
            'count': len(lines),
            'sample': lines[:5] if lines else []
        }
    except:
        return None

def get_table_primary_key(table_name):
    """Obtiene la primary key de una tabla desde los metadatos"""

    # Leer desde mxi_tables_fields.csv
    try:
        with open('mxi_tables_fields.csv', 'r', encoding='utf-8') as f:
            # Buscar campos que sean PRIMARY KEY
            pk_fields = []
            for line in f:
                parts = line.strip().split(',')
                if len(parts) >= 5:
                    table = parts[0].strip()
                    field = parts[1].strip()
                    pk_flag = parts[4].strip() if len(parts) > 4 else ''

                    if table == table_name and pk_flag == '1':
                        pk_fields.append(field)

            return pk_fields
    except:
        return []

def main():
    print(Colors.header("=" * 100))
    print(Colors.header("ANÁLISIS DE ERRORES DE PRIMARY KEY DUPLICADA"))
    print(Colors.header("=" * 100))
    print()

    print(Colors.info("Problema identificado:"))
    print("  - ORA-00001: Los registros ya existen en la base de datos")
    print("  - ORA-01400: CSV contiene NULLs en columnas NOT NULL")
    print()

    print(Colors.warning("Estrategias de solución:"))
    print()

    # Estrategia 1: Verificar si datos ya existen
    print(Colors.bold("1. VERIFICAR DATOS EXISTENTES"))
    print("   Los errores ORA-00001 indican que los datos ya están en la BD.")
    print("   Esto puede ocurrir si:")
    print("     - Ya se cargaron estos datos antes")
    print("     - Hubo una carga parcial previa exitosa")
    print()

    # Estrategia 2: Usar DELETE antes de INSERT
    print(Colors.bold("2. TRUNCAR Y RECARGAR (Recomendado)"))
    print("   Para tablas con ORA-00001:")
    print("     - Truncar la tabla antes de cargar")
    print("     - Recargar todos los datos desde cero")
    print("     - Esto elimina duplicados y garantiza consistencia")
    print()

    # Estrategia 3: Manejar NULLs
    print(Colors.bold("3. MANEJAR VALORES NULL (Para ORA-01400)"))
    print("   Tablas afectadas:")
    for table, errors in DUPLICATE_KEY_TABLES.items():
        if errors['ora01400'] > 0:
            print(f"     - {table}: {errors['ora01400']:,} registros con NULLs")
    print()
    print("   Opciones:")
    print("     a) Identificar columna NOT NULL problemática")
    print("     b) Verificar si hay valor default válido")
    print("     c) Limpiar CSV para llenar NULLs con valores válidos")
    print()

    # Análisis detallado
    print(Colors.header("=" * 100))
    print(Colors.header("ANÁLISIS DETALLADO POR TABLA"))
    print(Colors.header("=" * 100))
    print()

    for table, errors in DUPLICATE_KEY_TABLES.items():
        print(Colors.bold(f"{table}:"))

        # Primary key
        pk_fields = get_table_primary_key(table)
        if pk_fields:
            print(f"  Primary Key: {', '.join(pk_fields)}")
        else:
            print(f"  Primary Key: {Colors.warning('[No encontrada]')}")

        # Errores
        total_errors = errors['ora00001'] + errors['ora01400']
        pct_duplicates = (errors['ora00001'] / total_errors * 100) if total_errors > 0 else 0
        pct_nulls = (errors['ora01400'] / total_errors * 100) if total_errors > 0 else 0

        print(f"  Total errores: {total_errors:,}")
        print(f"    - {Colors.error('ORA-00001 (duplicados)')}: {errors['ora00001']:,} ({pct_duplicates:.1f}%)")
        if errors['ora01400'] > 0:
            print(f"    - {Colors.error('ORA-01400 (NULLs)')}: {errors['ora01400']:,} ({pct_nulls:.1f}%)")

        # Analizar registros bad
        bad_info = analyze_bad_records(table)
        if bad_info:
            print(f"  Registros rechazados: {bad_info['count']:,}")
            if bad_info['sample']:
                print(f"  {Colors.dim('(Ver archivo ' + bad_info['file'] + ' para detalles)')}")

        print()

    # Recomendaciones
    print(Colors.header("=" * 100))
    print(Colors.header("RECOMENDACIONES"))
    print(Colors.header("=" * 100))
    print()

    print(Colors.success("PASO 1: Verificar si datos ya están cargados"))
    print("  Comparar COUNT(*) en BD vs CSV:")
    print(Colors.dim("    python compare_csv_vs_db_colored.py"))
    print()

    print(Colors.success("PASO 2: Para tablas con solo ORA-00001 (duplicados)"))
    print("  Si los datos ya están en BD y son correctos:")
    print(Colors.dim("    -> No hacer nada, los datos ya están cargados ✓"))
    print()
    print("  Si necesitas recargar:")
    print(Colors.dim("    -> Truncar tabla y recargar"))
    print()

    print(Colors.success("PASO 3: Para tablas con ORA-01400 (NULLs)"))
    print("  Tablas que requieren atención especial:")
    for table, errors in DUPLICATE_KEY_TABLES.items():
        if errors['ora01400'] > 0:
            print(f"    - {Colors.warning(table)}: {errors['ora01400']:,} registros con NULLs")
    print()
    print("  Acción requerida:")
    print(Colors.dim("    1. Identificar columna problemática en el log"))
    print(Colors.dim("    2. Verificar CSV para esa columna"))
    print(Colors.dim("    3. Determinar valor default o limpiar datos"))
    print()

    # Crear script de truncate para tablas con duplicados
    print(Colors.info("¿Deseas generar script para truncar y recargar estas tablas?"))
    print(Colors.dim("  (El script se guardará en 'generated_sql/14_truncate_duplicate_tables.sql')"))
    print()

if __name__ == "__main__":
    main()
