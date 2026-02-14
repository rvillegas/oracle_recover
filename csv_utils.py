#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Utilidades para manejo de archivos CSV
"""

import os
import glob
import re

def get_table_csv_files(table_name, csv_dir="mxi_data"):
    """
    Encuentra archivos CSV para una tabla específica.

    Solo incluye:
    - TABLA.csv
    - TABLA_1.csv, TABLA_2.csv, ..., TABLA_999.csv

    NO incluye:
    - TABLA_ALGO.csv (donde ALGO no es un número)
    - TABLA_ALGO_1.csv

    Args:
        table_name: Nombre de la tabla (ej: "EQP_ASSMBL_BOM")
        csv_dir: Directorio donde están los CSVs

    Returns:
        Lista de rutas de archivos CSV ordenados
    """
    csv_files = []

    # Patrón 1: TABLA.csv (exacto)
    csv_exact = os.path.join(csv_dir, f"{table_name}.csv")
    if os.path.exists(csv_exact):
        csv_files.append(csv_exact)

    # Patrón 2: TABLA_N.csv donde N es un número de 1 a 999
    pattern = os.path.join(csv_dir, f"{table_name}_*.csv")
    candidates = glob.glob(pattern)

    # Filtrar solo los que tienen _N.csv donde N es número
    for candidate in candidates:
        basename = os.path.basename(candidate)
        # Remover extensión .csv
        name_without_ext = basename[:-4]

        # Debe ser exactamente TABLA_N
        if name_without_ext.startswith(f"{table_name}_"):
            suffix = name_without_ext[len(table_name) + 1:]  # El texto después de TABLA_

            # Verificar que el sufijo sea solo dígitos
            if suffix.isdigit():
                csv_files.append(candidate)

    return sorted(csv_files)


def verify_csv_files(table_name, csv_dir="mxi_data", verbose=True):
    """
    Verifica y muestra los archivos CSV encontrados para una tabla

    Args:
        table_name: Nombre de la tabla
        csv_dir: Directorio donde están los CSVs
        verbose: Si True, imprime los archivos encontrados

    Returns:
        Lista de archivos CSV
    """
    csv_files = get_table_csv_files(table_name, csv_dir)

    if verbose and csv_files:
        print(f"Archivos CSV para {table_name}:")
        for csv_file in csv_files:
            size_mb = os.path.getsize(csv_file) / (1024 * 1024)
            print(f"  - {os.path.basename(csv_file)} ({size_mb:.1f} MB)")

    return csv_files


# Test de la función
if __name__ == "__main__":
    import sys
    from utils.colors import Colors

    # Probar con tabla de ejemplo
    test_table = sys.argv[1] if len(sys.argv) > 1 else "EQP_ASSMBL_BOM"

    print(Colors.header("=" * 80))
    print(Colors.header(f"TEST: Búsqueda de CSVs para {test_table}"))
    print(Colors.header("=" * 80))
    print()

    # Buscar todos los archivos que empiezan con el nombre de la tabla
    all_matches = glob.glob(os.path.join("mxi_data", f"{test_table}*.csv"))
    print(Colors.warning(f"Búsqueda antigua (glob '{test_table}*.csv'): {len(all_matches)} archivos"))
    for f in sorted(all_matches):
        print(f"  - {os.path.basename(f)}")
    print()

    # Buscar con la nueva función
    correct_files = get_table_csv_files(test_table)
    print(Colors.success(f"Búsqueda correcta (solo {test_table}.csv y {test_table}_N.csv): {len(correct_files)} archivos"))
    for f in correct_files:
        print(f"  - {os.path.basename(f)}")
    print()

    # Mostrar archivos que fueron filtrados
    excluded = set(all_matches) - set(correct_files)
    if excluded:
        print(Colors.error(f"Archivos EXCLUIDOS (no pertenecen a esta tabla): {len(excluded)}"))
        for f in sorted(excluded):
            print(f"  - {os.path.basename(f)}")
    else:
        print(Colors.success("No hay archivos excluidos - todos son correctos"))

    print()
