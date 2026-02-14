#!/usr/bin/env python3
"""
Script para generar un resumen conciso de los resultados de carga
Muestra solo lo importante: registros cargados, rechazados y errores
"""

import os
import re
from collections import defaultdict

def parse_log_file(log_file):
    """Extrae solo la información relevante de un log"""
    try:
        with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()

        result = {
            'table': None,
            'csv_file': None,
            'total_read': 0,
            'loaded': 0,
            'rejected': 0,
            'errors': []
        }

        # Extraer nombre de tabla
        table_match = re.search(r'Table (\w+),', content)
        if table_match:
            result['table'] = table_match.group(1)

        # Extraer archivo CSV
        csv_match = re.search(r'Data File:\s+(.+\.csv)', content)
        if csv_match:
            result['csv_file'] = os.path.basename(csv_match.group(1).strip())

        # Extraer estadísticas
        read_match = re.search(r'Total logical records read:\s+(\d+)', content)
        if read_match:
            result['total_read'] = int(read_match.group(1))

        loaded_match = re.search(r'(\d+) Rows successfully loaded', content)
        if loaded_match:
            result['loaded'] = int(loaded_match.group(1))

        rejected_match = re.search(r'(\d+) Rows not loaded due to data errors', content)
        if rejected_match:
            result['rejected'] = int(rejected_match.group(1))

        # Extraer errores únicos (sin detalles de registros)
        ora_errors = re.findall(r'(ORA-\d+:[^\n]+)', content)
        if ora_errors:
            # Eliminar duplicados y detalles de registros específicos
            unique_errors = set()
            for error in ora_errors:
                # Limpiar el error de información específica de registros
                clean_error = re.sub(r'Record \d+:', '', error)
                clean_error = re.sub(r'Error on table \w+, column \w+\.', '', clean_error)
                clean_error = clean_error.strip()
                if clean_error:
                    unique_errors.add(clean_error)
            result['errors'] = sorted(list(unique_errors))

        # Detectar errores no-ORA
        if 'Field in data file exceeds maximum length' in content:
            result['errors'].append('Field exceeds maximum length')

        if 'MAXIMUM ERROR COUNT EXCEEDED' in content:
            result['errors'].append('MAXIMUM ERROR COUNT EXCEEDED (50 errors)')

        return result

    except Exception as e:
        return None

def main():
    log_dir = 'data_load_logs'

    if not os.path.exists(log_dir):
        print(f"ERROR: Directorio {log_dir} no existe")
        return

    print("=" * 100)
    print("RESUMEN CONCISO DE CARGA DE DATOS")
    print("=" * 100)
    print()

    # Estadísticas globales
    total_tables = 0
    total_read = 0
    total_loaded = 0
    total_rejected = 0
    tables_ok = 0
    tables_with_errors = 0
    tables_empty = 0

    results = []

    # Procesar todos los logs
    for filename in sorted(os.listdir(log_dir)):
        if not filename.endswith('.log'):
            continue

        log_file = os.path.join(log_dir, filename)
        result = parse_log_file(log_file)

        if result and result['table']:
            total_tables += 1
            total_read += result['total_read']
            total_loaded += result['loaded']
            total_rejected += result['rejected']

            if result['total_read'] == 0:
                tables_empty += 1
            elif result['rejected'] == 0 and result['loaded'] > 0:
                tables_ok += 1
            else:
                tables_with_errors += 1

            results.append(result)

    # Mostrar estadísticas globales
    print("ESTADÍSTICAS GLOBALES")
    print("-" * 100)
    print(f"Total de tablas procesadas:     {total_tables:,}")
    print(f"Registros leídos:               {total_read:,}")
    print(f"Registros cargados exitosos:    {total_loaded:,} ({100*total_loaded/max(total_read,1):.1f}%)")
    print(f"Registros rechazados:           {total_rejected:,} ({100*total_rejected/max(total_read,1):.1f}%)")
    print()
    print(f"Tablas sin datos (CSV vacío):   {tables_empty}")
    print(f"Tablas cargadas OK (sin error): {tables_ok}")
    print(f"Tablas con errores:             {tables_with_errors}")
    print()
    print("=" * 100)
    print()

    # Mostrar tablas con errores
    if tables_with_errors > 0:
        print("TABLAS CON ERRORES")
        print("-" * 100)
        print(f"{'Tabla':<35} {'CSV':<40} {'Leídos':>10} {'Cargados':>10} {'Rechazados':>10}")
        print("-" * 100)

        for r in results:
            if r['rejected'] > 0 or (r['total_read'] > 0 and r['loaded'] == 0):
                csv_name = r['csv_file'][:38] + '..' if len(r['csv_file']) > 40 else r['csv_file']
                print(f"{r['table']:<35} {csv_name:<40} {r['total_read']:>10,} {r['loaded']:>10,} {r['rejected']:>10,}")

                # Mostrar errores específicos
                if r['errors']:
                    for error in r['errors'][:3]:  # Máximo 3 errores por tabla
                        print(f"  -> {error}")
                    if len(r['errors']) > 3:
                        print(f"  -> ... y {len(r['errors'])-3} errores mas")

        print()
        print("=" * 100)
        print()

    # Mostrar tablas sin datos
    if tables_empty > 0:
        print("TABLAS SIN DATOS (CSV vacío o solo header)")
        print("-" * 100)
        empty_tables = [r['table'] for r in results if r['total_read'] == 0]

        # Mostrar en columnas
        for i in range(0, len(empty_tables), 4):
            line = "  ".join(f"{t:<23}" for t in empty_tables[i:i+4])
            print(line)

        print()
        print("=" * 100)
        print()

    # Mostrar tablas exitosas (solo resumen)
    if tables_ok > 0:
        print("TABLAS CARGADAS EXITOSAMENTE (sin errores)")
        print("-" * 100)
        ok_tables = [(r['table'], r['loaded']) for r in results
                     if r['rejected'] == 0 and r['loaded'] > 0]

        total_ok_records = sum(count for _, count in ok_tables)
        print(f"Total: {tables_ok} tablas, {total_ok_records:,} registros cargados")
        print()

        # Mostrar top 10 tablas con más datos
        print("Top 10 tablas con más registros:")
        for table, count in sorted(ok_tables, key=lambda x: x[1], reverse=True)[:10]:
            print(f"  {table:<35} {count:>10,} registros")

        print()
        print("=" * 100)
        print()

    # Guardar reporte detallado
    with open('load_summary.txt', 'w', encoding='utf-8') as f:
        f.write("RESUMEN DETALLADO DE CARGA DE DATOS\n")
        f.write("=" * 100 + "\n\n")

        f.write(f"Total tablas: {total_tables}\n")
        f.write(f"Registros leídos: {total_read:,}\n")
        f.write(f"Registros cargados: {total_loaded:,}\n")
        f.write(f"Registros rechazados: {total_rejected:,}\n\n")

        for r in sorted(results, key=lambda x: x['rejected'], reverse=True):
            f.write(f"\n{'='*100}\n")
            f.write(f"Tabla: {r['table']}\n")
            f.write(f"CSV: {r['csv_file']}\n")
            f.write(f"Registros leídos: {r['total_read']:,}\n")
            f.write(f"Registros cargados: {r['loaded']:,}\n")
            f.write(f"Registros rechazados: {r['rejected']:,}\n")

            if r['errors']:
                f.write(f"\nErrores:\n")
                for error in r['errors']:
                    f.write(f"  - {error}\n")

    print(f"Reporte detallado guardado en: load_summary.txt")

if __name__ == "__main__":
    main()
