#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Analiza archivos .sql para inferir PRIMARY KEYS desde los JOINs
Especialmente útil para las 28 tablas sin PK
"""

import re
import glob
import os
from collections import defaultdict
from colors import Colors

# Tablas sin PK que necesitamos encontrar
TABLES_WITHOUT_PK = [
    'ACFT_GROUP', 'ARC_ASSET', 'ARC_FAULT', 'ARC_INV_MAP', 'ARC_MESSAGE', 'ARC_TASK',
    'CAPACITY_PATTERN', 'EQP_PART_VENDOR', 'FAIL_DEFER_REF', 'OPR_BLOB',
    'ORG_CREW_SCHEDULE', 'ORG_HR', 'ORG_VENDOR_ACCOUNT', 'PPC_ACTIVITY',
    'PPC_LOC_CAPACITY', 'PPC_MILESTONE', 'PPC_PLAN', 'RECXFR_ASSET', 'RECXFR_FAULT',
    'RECXFR_INV_MAP', 'RECXFR_TASK', 'REF_ACFT_CAP_LEVEL', 'SD_FAULT_REFERENCE',
    'TASK_SCHED_RULE', 'UTL_PERM_SET', 'WPL_WORK_PACKAGE_SETUP_BLOB'
]

SQL_DIR = "sql"

def extract_joins_from_sql(sql_content):
    """
    Extrae condiciones de JOIN de un archivo SQL
    Retorna: [(tabla1, alias1, columna1, tabla2, alias2, columna2), ...]
    """
    joins = []

    # Normalizar SQL (quitar comentarios, newlines, etc.)
    sql_normalized = re.sub(r'--.*?\n', ' ', sql_content)  # Comentarios de línea
    sql_normalized = re.sub(r'/\*.*?\*/', ' ', sql_normalized, flags=re.DOTALL)  # Comentarios de bloque
    sql_normalized = re.sub(r'\s+', ' ', sql_normalized)  # Multiple spaces to single

    # Pattern para capturar JOINs:
    # JOIN tabla alias ON alias1.col1 = alias2.col2
    # También: alias1.col1 = alias2.col2 (en WHERE)

    # Patrón 1: JOIN table_name alias ON condition
    join_pattern = r'JOIN\s+(\w+)\s+(\w+)\s+ON\s+(.*?)(?:JOIN|WHERE|GROUP|ORDER|$)'
    matches = re.finditer(join_pattern, sql_normalized, re.IGNORECASE)

    for match in matches:
        table_name = match.group(1).upper()
        alias = match.group(2).upper()
        condition = match.group(3)

        # Extraer condiciones del tipo: alias1.col1 = alias2.col2
        condition_pattern = r'(\w+)\.(\w+)\s*=\s*(\w+)\.(\w+)'
        cond_matches = re.finditer(condition_pattern, condition)

        for cond in cond_matches:
            alias1 = cond.group(1).upper()
            col1 = cond.group(2).upper()
            alias2 = cond.group(3).upper()
            col2 = cond.group(4).upper()

            joins.append({
                'alias1': alias1,
                'col1': col1,
                'alias2': alias2,
                'col2': col2
            })

    return joins

def analyze_sql_files():
    """Analiza todos los archivos .sql y extrae JOINs"""
    print(Colors.info("Analizando archivos SQL..."))

    sql_files = glob.glob(os.path.join(SQL_DIR, "*.sql"))
    print(Colors.dim(f"  Archivos encontrados: {len(sql_files)}"))
    print()

    # Estructura: tabla -> [columnas en JOINs]
    table_join_columns = defaultdict(lambda: defaultdict(int))

    for sql_file in sql_files:
        try:
            with open(sql_file, 'r', encoding='utf-8', errors='ignore') as f:
                sql_content = f.read()

            # Extraer alias de tablas (FROM table_name alias)
            from_pattern = r'FROM\s+(\w+)\s+(\w+)'
            from_matches = re.finditer(from_pattern, sql_content, re.IGNORECASE)

            alias_to_table = {}
            for match in from_matches:
                table = match.group(1).upper()
                alias = match.group(2).upper()
                alias_to_table[alias] = table

            # Extraer JOINs también para alias
            join_pattern = r'JOIN\s+(\w+)\s+(\w+)'
            join_matches = re.finditer(join_pattern, sql_content, re.IGNORECASE)

            for match in join_matches:
                table = match.group(1).upper()
                alias = match.group(2).upper()
                alias_to_table[alias] = table

            # Extraer JOINs
            joins = extract_joins_from_sql(sql_content)

            for join in joins:
                alias1 = join['alias1']
                col1 = join['col1']
                alias2 = join['alias2']
                col2 = join['col2']

                # Resolver alias a nombre de tabla
                table1 = alias_to_table.get(alias1, alias1)
                table2 = alias_to_table.get(alias2, alias2)

                # Registrar columnas usadas en JOINs
                table_join_columns[table1][col1] += 1
                table_join_columns[table2][col2] += 1

        except Exception as e:
            print(Colors.dim(f"  [!] Error leyendo {os.path.basename(sql_file)}: {e}"))

    return table_join_columns

print(Colors.header("=" * 120))
print(Colors.header("INFERENCIA DE PRIMARY KEYS DESDE JOINs EN ARCHIVOS SQL"))
print(Colors.header("=" * 120))
print()

# Analizar archivos SQL
table_join_columns = analyze_sql_files()

# Mostrar resultados para tablas sin PK
print(Colors.header("COLUMNAS MÁS USADAS EN JOINs (CANDIDATAS A PK):"))
print("-" * 120)
print(f"{'Tabla':<35} {'Columnas (frecuencia en JOINs)'}")
print("-" * 120)

found_count = 0
not_found_count = 0

for table_name in sorted(TABLES_WITHOUT_PK):
    if table_name in table_join_columns:
        columns = table_join_columns[table_name]

        # Ordenar por frecuencia
        sorted_cols = sorted(columns.items(), key=lambda x: x[1], reverse=True)

        # Mostrar top 5 columnas
        top_cols = ', '.join([f"{col}({count})" for col, count in sorted_cols[:5]])

        print(f"{table_name:<35} {top_cols}")
        found_count += 1
    else:
        print(f"{table_name:<35} {Colors.dim('No encontrada en JOINs')}")
        not_found_count += 1

print()
print(Colors.header("=" * 120))
print(Colors.header("RESUMEN"))
print(Colors.header("=" * 120))
print()
print(f"Tablas sin PK analizadas:          {len(TABLES_WITHOUT_PK):>10,}")
print(f"Encontradas en SQL JOINs:          {Colors.success(f'{found_count:>10,}')}")
print(f"No encontradas:                    {Colors.warning(f'{not_found_count:>10,}')}")
print()
print(Colors.dim("NOTA: Las columnas con mayor frecuencia en JOINs son las más probables PKs"))
print()
