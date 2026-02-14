#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Encontrar y analizar registros faltantes de EVT_EVENT
"""

import os
import csv
import sys
import oracledb
from collections import defaultdict

csv.field_size_limit(10000000)  # 10MB limit

DB_USER = "C##MAINTENIX"
DB_PASSWORD = "Maintenix2024"
DB_DSN = "localhost:1521/MXI_VIVA"

def get_existing_pks(cursor):
    """Obtener PKs existentes"""
    print("  Consultando PKs existentes en BD...")
    cursor.execute("SELECT EVENT_DB_ID, EVENT_ID FROM EVT_EVENT")
    return set((row[0], row[1]) for row in cursor.fetchall())

def get_csv_pks():
    """Obtener PKs de CSVs"""
    csv_dir = r'd:\proyectos\py\oracle_recover\mxi_data'
    csv_files = ['EVT_EVENT_1.csv', 'EVT_EVENT_2.csv', 'EVT_EVENT_3.csv']

    all_pks = {}  # pk -> (archivo, row_data)

    for csv_file in csv_files:
        filepath = os.path.join(csv_dir, csv_file)
        if not os.path.exists(filepath):
            continue

        print(f"  Leyendo {csv_file}...")
        with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
            reader = csv.DictReader(f, delimiter='|')
            for row in reader:
                try:
                    pk = (int(row['EVENT_DB_ID']), int(row['EVENT_ID']))
                    if pk not in all_pks:
                        all_pks[pk] = (csv_file, row)
                except (ValueError, KeyError) as e:
                    pass  # Skip invalid rows

    return all_pks

def analyze_record_problems(row, columns_info):
    """Analizar problemas en un registro"""
    problems = []

    # Columnas y sus límites
    varchar_limits = {
        'EVENT_TYPE_CD': 8,
        'STAGE_REASON_CD': 16,
        'EVENT_STATUS_CD': 16,
        'EVENT_REASON_CD': 8,
        'SCHED_PRIORITY_CD': 8,
        'DATA_SOURCE_CD': 8,
        'EVENT_SDESC': 500,
        'EXT_KEY_SDESC': 80,
        'CONTACT_INFO_SDESC': 80,
        'EVENT_LDESC': 4000,
        'DOC_REF_SDESC': 80,
        'REVISION_USER': 30,
    }

    for col, max_len in varchar_limits.items():
        if col in row and row[col]:
            actual_len = len(row[col])
            if actual_len > max_len:
                problems.append({
                    'column': col,
                    'issue': 'TOO_LONG',
                    'max': max_len,
                    'actual': actual_len,
                    'excess': actual_len - max_len,
                    'fix': f'SUBSTR({col}, 1, {max_len})'
                })

    # Verificar campos numéricos
    numeric_cols = ['EVENT_DB_ID', 'EVENT_ID', 'H_EVENT_DB_ID', 'H_EVENT_ID',
                    'NH_EVENT_DB_ID', 'NH_EVENT_ID', 'RSTAT_CD', 'CTRL_DB_ID',
                    'REVISION_DB_ID', 'HIST_BOOL', 'EDITOR_HR_DB_ID', 'EDITOR_HR_ID']

    for col in numeric_cols:
        if col in row and row[col]:
            try:
                int(row[col])
            except ValueError:
                problems.append({
                    'column': col,
                    'issue': 'INVALID_NUMBER',
                    'value': row[col][:50],
                    'fix': 'TO_NUMBER(...) o NULL'
                })

    return problems

def main():
    print("=" * 100)
    print("ANÁLISIS DE REGISTROS FALTANTES EN EVT_EVENT")
    print("=" * 100)

    conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    cursor = conn.cursor()

    # Obtener estructura de columnas
    cursor.execute("""
        SELECT column_name, data_type, data_length
        FROM user_tab_columns
        WHERE table_name = 'EVT_EVENT'
        ORDER BY column_id
    """)
    columns_info = {r[0]: {'type': r[1], 'length': r[2]} for r in cursor.fetchall()}

    print(f"\nTabla EVT_EVENT tiene {len(columns_info)} columnas")

    # Obtener PKs existentes
    existing_pks = get_existing_pks(cursor)
    print(f"  Registros en BD: {len(existing_pks):,}")

    # Obtener PKs de CSV
    print("\nLeyendo archivos CSV...")
    csv_data = get_csv_pks()
    print(f"  Registros únicos en CSVs: {len(csv_data):,}")

    # Encontrar faltantes
    missing_pks = set(csv_data.keys()) - existing_pks
    print(f"\n  REGISTROS FALTANTES: {len(missing_pks):,}")

    if not missing_pks:
        print("\n¡No hay registros faltantes!")
        conn.close()
        return

    # Analizar problemas
    print("\n" + "=" * 100)
    print("ANÁLISIS DE PROBLEMAS EN REGISTROS FALTANTES")
    print("=" * 100)

    problem_summary = defaultdict(lambda: defaultdict(int))
    records_with_issues = []

    for pk in sorted(list(missing_pks)[:100]):  # Analizar primeros 100
        csv_file, row = csv_data[pk]
        problems = analyze_record_problems(row, columns_info)

        if problems:
            records_with_issues.append((pk, csv_file, problems))
            for p in problems:
                problem_summary[p['issue']][p['column']] += 1

    # Mostrar resumen de problemas
    print("\nRESUMEN DE PROBLEMAS (primeros 100 registros analizados):")
    print("-" * 80)

    for issue_type, columns in sorted(problem_summary.items()):
        print(f"\n{issue_type}:")
        for col, count in sorted(columns.items(), key=lambda x: -x[1]):
            if issue_type == 'TOO_LONG':
                # Encontrar ejemplo
                for pk, csv_file, problems in records_with_issues:
                    for p in problems:
                        if p['column'] == col and p['issue'] == 'TOO_LONG':
                            print(f"  {col}: {count} casos (máx permitido: {p['max']}, encontrado hasta: {p['actual']} chars)")
                            break
                    break
            else:
                print(f"  {col}: {count} casos")

    # Mostrar detalle de algunos registros
    print("\n" + "=" * 100)
    print("DETALLE DE PRIMEROS 5 REGISTROS CON PROBLEMAS")
    print("=" * 100)

    for pk, csv_file, problems in records_with_issues[:5]:
        print(f"\nEVENT_DB_ID={pk[0]}, EVENT_ID={pk[1]} ({csv_file})")
        for p in problems:
            print(f"  - {p['column']}: {p['issue']}", end='')
            if 'max' in p:
                print(f" (máx={p['max']}, actual={p['actual']})")
            elif 'value' in p:
                print(f" (valor='{p['value']}')")
            else:
                print()
            print(f"    FIX: {p['fix']}")

    # Generar solución
    print("\n" + "=" * 100)
    print("SOLUCIÓN PROPUESTA")
    print("=" * 100)

    print("""
Para cargar estos registros, se debe:

1. TRUNCAR campos largos en el archivo CTL:
   - EVENT_SDESC: SUBSTR(:EVENT_SDESC, 1, 500)
   - EVENT_LDESC: SUBSTR(:EVENT_LDESC, 1, 4000)
   - REVISION_USER: SUBSTR(:REVISION_USER, 1, 30)
   - (otros campos según el análisis)

2. MANEJAR números inválidos:
   - DECODE(:RSTAT_CD, '', NULL, TO_NUMBER(:RSTAT_CD))

3. O usar Python con oracledb para inserción directa con manejo de errores.
    """)

    conn.close()

    # Guardar lista de PKs faltantes
    output_file = r'd:\proyectos\py\oracle_recover\evt_event_missing_pks.txt'
    with open(output_file, 'w') as f:
        for pk in sorted(missing_pks):
            f.write(f"{pk[0]}|{pk[1]}\n")
    print(f"\nLista de PKs faltantes guardada en: {output_file}")
    print(f"Total: {len(missing_pks):,} registros")

if __name__ == "__main__":
    main()
