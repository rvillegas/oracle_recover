#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Analizar los registros faltantes de EVT_EVENT y determinar causas específicas
"""

import os
import csv
import sys
import oracledb
from collections import defaultdict

# Aumentar límite de campo CSV
csv.field_size_limit(sys.maxsize)

DB_USER = "C##MAINTENIX"
DB_PASSWORD = "Maintenix2024"
DB_DSN = "localhost:1521/MXI_VIVA"

def get_table_columns_info(cursor):
    """Obtener información de columnas de EVT_EVENT"""
    cursor.execute("""
        SELECT column_name, data_type, data_length, data_precision, nullable
        FROM user_tab_columns
        WHERE table_name = 'EVT_EVENT'
        ORDER BY column_id
    """)
    return {row[0]: {
        'type': row[1],
        'length': row[2],
        'precision': row[3],
        'nullable': row[4]
    } for row in cursor.fetchall()}

def get_existing_event_ids(cursor):
    """Obtener todos los EVENT_ID existentes en BD"""
    cursor.execute("SELECT EVENT_DB_ID, EVENT_ID FROM EVT_EVENT")
    return set((row[0], row[1]) for row in cursor.fetchall())

def analyze_csv_records():
    """Analizar registros de CSV"""
    csv_dir = r'd:\proyectos\py\oracle_recover\mxi_data'
    csv_files = ['EVT_EVENT_1.csv', 'EVT_EVENT_2.csv', 'EVT_EVENT_3.csv']

    all_records = {}
    duplicates_in_csv = []

    for csv_file in csv_files:
        filepath = os.path.join(csv_dir, csv_file)
        if not os.path.exists(filepath):
            continue

        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            reader = csv.DictReader(f, delimiter='|')
            for row in reader:
                key = (int(row['EVENT_DB_ID']), int(row['EVENT_ID']))
                if key in all_records:
                    duplicates_in_csv.append(key)
                else:
                    all_records[key] = row

    return all_records, duplicates_in_csv

def analyze_value_problems(record, columns_info):
    """Analizar problemas potenciales en un registro"""
    problems = []

    for col_name, value in record.items():
        if col_name not in columns_info:
            continue

        col_info = columns_info[col_name]

        # Verificar longitud para campos VARCHAR2/CHAR
        if col_info['type'] in ('VARCHAR2', 'CHAR') and value:
            max_len = col_info['length']
            actual_len = len(value)
            if actual_len > max_len:
                problems.append({
                    'column': col_name,
                    'issue': 'VALUE_TOO_LONG',
                    'max_length': max_len,
                    'actual_length': actual_len,
                    'value_preview': value[:100] + '...' if len(value) > 100 else value,
                    'solution': f'Truncar a {max_len} caracteres'
                })

        # Verificar campos numéricos
        if col_info['type'] == 'NUMBER' and value:
            try:
                if '.' in value:
                    float(value)
                else:
                    int(value)
            except ValueError:
                problems.append({
                    'column': col_name,
                    'issue': 'INVALID_NUMBER',
                    'value': value[:50],
                    'solution': 'Convertir a NULL o valor numérico válido'
                })

        # Verificar campos de fecha
        if col_info['type'] in ('DATE', 'TIMESTAMP') and value:
            # Verificar formato básico
            if value and not value[0].isdigit():
                problems.append({
                    'column': col_name,
                    'issue': 'INVALID_DATE_FORMAT',
                    'value': value[:30],
                    'solution': 'Corregir formato de fecha'
                })

    return problems

def main():
    print("=" * 100)
    print("ANÁLISIS DETALLADO DE REGISTROS FALTANTES EN EVT_EVENT")
    print("=" * 100)
    print()

    # Conectar a BD
    conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    cursor = conn.cursor()

    # Obtener info de columnas
    print("Obteniendo estructura de tabla EVT_EVENT...")
    columns_info = get_table_columns_info(cursor)
    print(f"  Columnas: {len(columns_info)}")

    # Columnas con límites de longitud relevantes
    print("\nColumnas VARCHAR2/CHAR con sus límites:")
    for col, info in columns_info.items():
        if info['type'] in ('VARCHAR2', 'CHAR'):
            print(f"  {col}: {info['type']}({info['length']})")
    print()

    # Obtener IDs existentes
    print("Obteniendo registros existentes en BD...")
    existing_ids = get_existing_event_ids(cursor)
    print(f"  Registros en BD: {len(existing_ids):,}")

    # Analizar CSVs
    print("\nAnalizando archivos CSV...")
    csv_records, csv_duplicates = analyze_csv_records()
    print(f"  Registros únicos en CSVs: {len(csv_records):,}")
    print(f"  Duplicados dentro de CSVs: {len(csv_duplicates)}")

    # Encontrar faltantes
    missing_keys = set(csv_records.keys()) - existing_ids
    print(f"\n  Registros faltantes (en CSV pero no en BD): {len(missing_keys)}")

    if not missing_keys:
        print("\n¡No hay registros faltantes! La tabla está completa.")
        conn.close()
        return

    # Analizar cada registro faltante
    print("\n" + "=" * 100)
    print("DETALLE DE CADA REGISTRO FALTANTE")
    print("=" * 100)

    for i, key in enumerate(sorted(missing_keys), 1):
        record = csv_records[key]
        print(f"\n{'─' * 100}")
        print(f"REGISTRO {i}: EVENT_DB_ID={key[0]}, EVENT_ID={key[1]}")
        print(f"{'─' * 100}")

        # Mostrar algunos campos clave
        print(f"  EVENT_TYPE_CD: {record.get('EVENT_TYPE_CD', 'N/A')}")
        print(f"  EVENT_STATUS_CD: {record.get('EVENT_STATUS_CD', 'N/A')}")
        print(f"  EVENT_LDESC (primeros 100 chars): {record.get('EVENT_LDESC', '')[:100]}")

        # Analizar problemas
        problems = analyze_value_problems(record, columns_info)

        if problems:
            print(f"\n  PROBLEMAS DETECTADOS ({len(problems)}):")
            for j, prob in enumerate(problems, 1):
                print(f"\n  {j}. Columna: {prob['column']}")
                print(f"     Problema: {prob['issue']}")
                if 'max_length' in prob:
                    print(f"     Longitud máxima: {prob['max_length']}, Actual: {prob['actual_length']}")
                if 'value_preview' in prob:
                    print(f"     Valor (preview): {prob['value_preview']}")
                if 'value' in prob:
                    print(f"     Valor: {prob['value']}")
                print(f"     Solución: {prob['solution']}")
        else:
            print("\n  No se detectaron problemas de formato obvios.")
            print("  El problema puede ser:")
            print("    - Violación de FK (referencia a registro que no existe)")
            print("    - Violación de constraint CHECK")
            print("    - Problema con valores NULL en campos NOT NULL")

    # Resumen de soluciones
    print("\n" + "=" * 100)
    print("RESUMEN Y SOLUCIONES PROPUESTAS")
    print("=" * 100)

    all_problems = defaultdict(list)
    for key in missing_keys:
        record = csv_records[key]
        problems = analyze_value_problems(record, columns_info)
        for prob in problems:
            all_problems[prob['issue']].append((key, prob))

    if all_problems:
        print("\nProblemas encontrados:")
        for issue_type, issues in all_problems.items():
            print(f"\n  {issue_type}: {len(issues)} casos")

            if issue_type == 'VALUE_TOO_LONG':
                # Agrupar por columna
                by_column = defaultdict(list)
                for key, prob in issues:
                    by_column[prob['column']].append((key, prob))

                for col, col_issues in by_column.items():
                    max_actual = max(p['actual_length'] for _, p in col_issues)
                    max_allowed = col_issues[0][1]['max_length']
                    print(f"    - {col}: {len(col_issues)} registros, max encontrado: {max_actual} chars (límite: {max_allowed})")
                    print(f"      SOLUCIÓN: SUBSTR({col}, 1, {max_allowed})")

            elif issue_type == 'INVALID_NUMBER':
                for key, prob in issues[:3]:  # Mostrar primeros 3
                    print(f"    - {prob['column']}: valor '{prob['value']}'")
                print(f"      SOLUCIÓN: Convertir a NULL o extraer parte numérica")

    conn.close()

    # Generar script de inserción con correcciones
    print("\n" + "=" * 100)
    print("¿Desea generar un script SQL para insertar estos registros con correcciones?")
    print("El script truncará campos largos y convertirá valores inválidos a NULL")
    print("=" * 100)

if __name__ == "__main__":
    main()
