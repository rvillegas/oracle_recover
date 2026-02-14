#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Encuentra las PRIMARY KEYS reales analizando la cardinalidad de columnas en los CSVs
Para las 47 tablas que no tienen PK en Oracle
"""

import oracledb
import csv
import os
import glob
from collections import defaultdict
from colors import Colors

# Configuración
DB_USER = "system"
DB_PASSWORD = "sara1daniel"
DB_DSN = "localhost:1521/MXI_VIVA"

CSV_DIR = "mxi_data"
RELATIONS_FILE = "mxi_tables_relations.csv"

# Lista de tablas sin PK (de analyze_missing_pks.py)
TABLES_WITHOUT_PK = [
    'ACFT_GROUP', 'ARC_ASSET', 'ARC_FAULT', 'ARC_INV_MAP', 'ARC_MESSAGE', 'ARC_TASK',
    'CAPACITY_PATTERN', 'EQP_PART_VENDOR', 'EVT_EVENT', 'FAIL_DEFER_REF', 'FC_MODEL',
    'FL_LEG_NOTE', 'INV_KIT', 'INV_OIL_STATUS_LOG', 'MIM_DB', 'OPR_BLOB',
    'ORG_CREW_SCHEDULE', 'ORG_HR', 'ORG_VENDOR_ACCOUNT', 'PPC_ACTIVITY',
    'PPC_LOC_CAPACITY', 'PPC_MILESTONE', 'PPC_PLAN', 'RECXFR_ASSET', 'RECXFR_FAULT',
    'RECXFR_INV_MAP', 'RECXFR_TASK', 'REF_ACFT_CAP_LEVEL', 'REF_ENG_UNIT',
    'REF_INV_COND', 'REF_LRP_CONFIG_SEV', 'REF_LRP_DURATION_MODE', 'REF_PO_AUTH_LVL_STATUS',
    'REF_PO_PAYMENT_INFO', 'REF_QUICKTEXT_TYPE', 'REF_REFERENCE_REQUEST_STATUS',
    'REF_WARRANTY_EVAL_STATUS', 'REF_WARRANTY_STATUS', 'REF_WARRANTY_TERMS_STATE',
    'SCHED_PART', 'SD_FAULT_REFERENCE', 'TASK_SCHED_RULE', 'UTL_PERM_SET',
    'UTL_WORK_ITEM_TYPE', 'WPL_WORK_PACKAGE_SETUP_BLOB'
]

def get_csv_files(table_name):
    """Encuentra todos los archivos CSV para una tabla"""
    csv_files = []

    # Patrón 1: TABLE.csv
    csv_pattern1 = os.path.join(CSV_DIR, f"{table_name}.csv")
    if os.path.exists(csv_pattern1):
        csv_files.append(csv_pattern1)

    # Patrón 2: TABLE_*.csv
    csv_pattern2 = os.path.join(CSV_DIR, f"{table_name}_*.csv")
    csv_files.extend(glob.glob(csv_pattern2))

    return sorted(csv_files)

def analyze_csv_cardinality(csv_files, limit=None):
    """Analiza la cardinalidad de cada columna en los CSVs"""
    if not csv_files:
        return None, 0

    column_values = defaultdict(set)
    total_rows = 0

    for csv_file in csv_files:
        with open(csv_file, 'r', encoding='utf-8', errors='ignore') as f:
            reader = csv.reader(f, delimiter='|')
            header = next(reader)

            for row_num, row in enumerate(reader, 1):
                total_rows += 1

                for i, col_name in enumerate(header):
                    if i < len(row):
                        val = row[i].strip()
                        if val:  # Solo valores no vacíos
                            column_values[col_name.strip()].add(val)

                # Limitar para pruebas
                if limit and total_rows >= limit:
                    break

        if limit and total_rows >= limit:
            break

    # Calcular cardinalidad
    cardinality = {}
    for col_name, values in column_values.items():
        unique_count = len(values)
        pct = 100 * unique_count / total_rows if total_rows > 0 else 0
        cardinality[col_name] = {
            'unique_count': unique_count,
            'total_rows': total_rows,
            'percentage': pct
        }

    return cardinality, total_rows

def find_pk_candidates(cardinality, total_rows):
    """Encuentra candidatos a PK (columnas con 100% de cardinalidad)"""
    if not cardinality:
        return []

    candidates = []

    # Buscar columnas individuales con 100% cardinalidad
    for col_name, info in cardinality.items():
        if info['percentage'] >= 99.9:  # 100% o muy cerca
            candidates.append({
                'columns': [col_name],
                'unique_count': info['unique_count'],
                'percentage': info['percentage']
            })

    return candidates

print(Colors.header("=" * 120))
print(Colors.header("IDENTIFICACIÓN DE PRIMARY KEYS REALES DESDE CSVs"))
print(Colors.header("=" * 120))
print()

# Procesar cada tabla
tables_with_csv = []
tables_without_csv = []
tables_with_pk_candidates = []
tables_without_pk_candidates = []

for table_name in TABLES_WITHOUT_PK:
    csv_files = get_csv_files(table_name)

    if not csv_files:
        tables_without_csv.append(table_name)
        continue

    tables_with_csv.append(table_name)

    print(Colors.info(f"Analizando: {table_name}"))
    print(Colors.dim(f"  CSVs: {len(csv_files)} archivo(s)"))

    # Analizar cardinalidad (limitar a 10,000 registros para rapidez)
    cardinality, total_rows = analyze_csv_cardinality(csv_files, limit=10000)

    if not cardinality:
        print(Colors.error(f"  [XX] No se pudo leer el CSV"))
        print()
        continue

    print(Colors.dim(f"  Registros analizados: {total_rows:,}"))

    # Encontrar candidatos a PK
    pk_candidates = find_pk_candidates(cardinality, total_rows)

    if pk_candidates:
        print(Colors.success(f"  [OK] {len(pk_candidates)} candidato(s) a PK:"))
        for candidate in pk_candidates[:5]:  # Mostrar máximo 5
            cols = ', '.join(candidate['columns'])
            pct = candidate['percentage']
            print(f"       - {cols} ({pct:.1f}% únicos)")

        tables_with_pk_candidates.append({
            'table': table_name,
            'candidates': pk_candidates,
            'total_rows': total_rows
        })
    else:
        print(Colors.warning(f"  [!] No se encontraron candidatos a PK (columnas con 100% cardinalidad)"))
        print(Colors.dim(f"      Top 5 columnas por cardinalidad:"))

        # Mostrar top 5 columnas por cardinalidad
        sorted_cols = sorted(cardinality.items(), key=lambda x: x[1]['percentage'], reverse=True)
        for col_name, info in sorted_cols[:5]:
            print(f"        - {col_name}: {info['percentage']:.1f}% ({info['unique_count']:,} únicos)")

        tables_without_pk_candidates.append(table_name)

    print()

# Resumen
print(Colors.header("=" * 120))
print(Colors.header("RESUMEN"))
print(Colors.header("=" * 120))
print()

print(f"Total tablas sin PK en Oracle:     {len(TABLES_WITHOUT_PK):>10,}")
print(f"Tablas con CSVs disponibles:       {len(tables_with_csv):>10,}")
print(f"Tablas sin CSVs:                   {len(tables_without_csv):>10,}")
print()
print(f"Tablas con candidatos a PK:        {Colors.success(f'{len(tables_with_pk_candidates):>10,}')}")
print(f"Tablas sin candidatos a PK:        {Colors.warning(f'{len(tables_without_pk_candidates):>10,}')}")
print()

if tables_with_pk_candidates:
    print(Colors.header("TABLAS CON PRIMARY KEY IDENTIFICADA:"))
    print("-" * 120)
    print(f"{'Tabla':<35} {'Columnas PK (cardinalidad 100%)':<60} {'Registros'}")
    print("-" * 120)

    for item in tables_with_pk_candidates:
        table_name = item['table']
        # Mostrar solo el primer candidato (usualmente el mejor)
        first_candidate = item['candidates'][0]
        cols = ', '.join(first_candidate['columns'])
        total = item['total_rows']

        print(f"{table_name:<35} {cols:<60} {total:>10,}")

    print()

if tables_without_csv:
    print(Colors.warning("TABLAS SIN CSVs DISPONIBLES:"))
    print("-" * 80)
    for table_name in tables_without_csv:
        print(f"  - {table_name}")
    print()

print(Colors.header("=" * 120))
print(Colors.success("ANÁLISIS COMPLETADO"))
print(Colors.header("=" * 120))
print()
print("Siguiente paso:")
print("  Para cada tabla con PK identificada, crear script para agregar la PRIMARY KEY")
print()
