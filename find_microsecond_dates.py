#!/usr/bin/env python3
"""
Busca archivos CSV que tengan fechas con microsegundos
"""

import os
import re

def check_csv_for_microseconds(csv_file):
    """Verifica si un CSV tiene fechas con microsegundos"""
    try:
        with open(csv_file, 'r', encoding='utf-8', errors='ignore') as f:
            # Leer las primeras 10 líneas
            for i in range(10):
                line = f.readline()
                if not line:
                    break

                # Buscar patrón de fecha con microsegundos: YYYY-MM-DD HH:MM:SS.FFFFFF
                if re.search(r'\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\.\d{6}', line):
                    return True
        return False
    except:
        return False

def main():
    csv_dir = 'mxi_data'

    print("=" * 100)
    print("BÚSQUEDA DE FECHAS CON MICROSEGUNDOS EN CSVs")
    print("=" * 100)
    print()

    tables_with_microseconds = []

    for filename in sorted(os.listdir(csv_dir)):
        if not filename.endswith('.csv'):
            continue

        csv_file = os.path.join(csv_dir, filename)
        if check_csv_for_microseconds(csv_file):
            # Extraer nombre base de tabla (sin número y sin .csv)
            base_name = filename[:-4].upper()
            match = re.match(r'^(.+?)_(\d+)$', base_name)
            if match:
                table_name = match.group(1)
            else:
                table_name = base_name

            if table_name not in tables_with_microseconds:
                tables_with_microseconds.append(table_name)
                print(f"  {table_name} (ejemplo: {filename})")

    print()
    print(f"Total de tablas con microsegundos: {len(tables_with_microseconds)}")
    print()

    # Guardar lista
    with open('tables_with_microseconds.txt', 'w') as f:
        for table in sorted(tables_with_microseconds):
            f.write(f"{table}\n")

    print(f"Lista guardada en: tables_with_microseconds.txt")

if __name__ == "__main__":
    main()
