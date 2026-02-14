#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Genera un resumen CSV de todos los errores en el folder errors/
Formato: tabla,cantidad,error
"""

import os
import csv
from collections import defaultdict
from colors import Colors

# Aumentar límite de tamaño de campo CSV
csv.field_size_limit(10485760)

ERROR_DIR = "errors"

def extract_error_message(error_msg):
    """Retorna el mensaje de error completo limpio"""
    if not error_msg:
        return "UNKNOWN"

    # Limpiar mensaje (remover saltos de línea, espacios extras)
    cleaned = error_msg.strip()
    cleaned = cleaned.replace('\n', ' ').replace('\r', ' ')
    cleaned = ' '.join(cleaned.split())

    return cleaned

def analyze_error_file(csv_file):
    """Analiza un archivo de errores y retorna estadísticas por tipo de error"""

    table_name = os.path.splitext(os.path.basename(csv_file))[0]
    error_counts = defaultdict(int)
    total_errors = 0

    try:
        with open(csv_file, 'r', encoding='utf-8', errors='ignore') as f:
            reader = csv.reader(f, delimiter='|')
            header = next(reader)

            # Verificar que tenga columna ERROR
            if 'ERROR' not in header:
                return None

            error_col_idx = header.index('ERROR')

            # Leer todas las filas
            for row in reader:
                if error_col_idx < len(row):
                    error_msg = row[error_col_idx].strip()
                    if error_msg:
                        total_errors += 1
                        error_full = extract_error_message(error_msg)
                        error_counts[error_full] += 1

        return table_name, total_errors, error_counts

    except Exception as e:
        print(Colors.error(f"  [ERROR] {table_name}: {e}"))
        return None

def main():
    print(Colors.header("=" * 100))
    print(Colors.header("RESUMEN DE ERRORES"))
    print(Colors.header("=" * 100))
    print()

    if not os.path.exists(ERROR_DIR):
        print(Colors.error(f"Directorio {ERROR_DIR}/ no existe"))
        return

    # Obtener todos los CSVs en errors/
    error_files = [
        os.path.join(ERROR_DIR, f)
        for f in os.listdir(ERROR_DIR)
        if f.endswith('.csv')
    ]

    if not error_files:
        print(Colors.warning("No se encontraron archivos CSV en errors/"))
        return

    print(Colors.info(f"Archivos encontrados: {len(error_files)}"))
    print()

    # Procesar cada archivo
    all_results = []
    total_tables = 0
    total_errors = 0

    for csv_file in sorted(error_files):
        result = analyze_error_file(csv_file)
        if result:
            table_name, error_count, error_counts = result
            total_tables += 1
            total_errors += error_count

            # Agregar una línea por cada tipo de error
            for error_type, count in sorted(error_counts.items()):
                all_results.append({
                    'tabla': table_name,
                    'cantidad': count,
                    'error': error_type
                })

            print(Colors.dim(f"  {table_name}: {error_count:,} errores"))

    # Guardar resultado en CSV
    output_file = "error_summary.csv"
    with open(output_file, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['tabla', 'cantidad', 'error'])
        writer.writeheader()
        writer.writerows(all_results)

    print()
    print(Colors.header("=" * 100))
    print(Colors.success(f"RESUMEN GENERADO: {output_file}"))
    print(Colors.header("=" * 100))
    print()
    print(f"  Total tablas con errores:  {total_tables:>6,}")
    print(f"  Total registros con error: {total_errors:>6,}")
    print()

if __name__ == "__main__":
    main()
