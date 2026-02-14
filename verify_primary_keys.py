#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Verifica que las PRIMARY KEYS en Oracle coincidan con las definidas en mxi_tables_relations.csv
"""

import oracledb
import csv
from collections import defaultdict
from colors import Colors

# Configuración
DB_USER = "system"
DB_PASSWORD = "sara1daniel"
DB_DSN = "localhost:1521/MXI_VIVA"

RELATIONS_FILE = "mxi_tables_relations.csv"

print(Colors.header("=" * 120))
print(Colors.header("VERIFICACIÓN DE PRIMARY KEYS"))
print(Colors.header("=" * 120))
print()

# 1. Leer PKs desde el archivo de relaciones
print(Colors.info("1. Leyendo PKs desde mxi_tables_relations.csv..."))

# Extraer las PKs únicas de cada tabla desde las relaciones
# La PK está en R_TABLE_NAME + R_PK
expected_pks = {}

with open(RELATIONS_FILE, 'r', encoding='utf-8') as f:
    reader = csv.DictReader(f)
    for row in reader:
        r_table = row['R_TABLE_NAME']
        r_pk_name = row['R_PK']

        if r_table and r_pk_name and r_table not in ['', 'NULL']:
            if r_table not in expected_pks:
                expected_pks[r_table] = r_pk_name

print(Colors.success(f"[OK] {len(expected_pks)} tablas con PK en archivo de relaciones"))
print()

# 2. Obtener PKs desde Oracle
print(Colors.info("2. Obteniendo PKs desde Oracle..."))

connection = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
cursor = connection.cursor()

# Obtener todas las PKs
cursor.execute("""
    SELECT
        c.table_name,
        c.constraint_name,
        LISTAGG(cc.column_name, ', ') WITHIN GROUP (ORDER BY cc.position) as columns
    FROM user_constraints c
    JOIN user_cons_columns cc ON c.constraint_name = cc.constraint_name
    WHERE c.constraint_type = 'P'
    GROUP BY c.table_name, c.constraint_name
    ORDER BY c.table_name
""")

oracle_pks = {}
for table_name, constraint_name, columns in cursor.fetchall():
    oracle_pks[table_name] = {
        'constraint_name': constraint_name,
        'columns': columns
    }

cursor.close()
connection.close()

print(Colors.success(f"[OK] {len(oracle_pks)} tablas con PK en Oracle"))
print()

# 3. Comparar
print(Colors.header("=" * 120))
print(Colors.header("COMPARACIÓN DE PRIMARY KEYS"))
print(Colors.header("=" * 120))
print()

mismatches = []
matches = []
missing_in_oracle = []
missing_in_file = []

# Verificar tablas en el archivo de relaciones
for table_name in sorted(expected_pks.keys()):
    expected_pk_name = expected_pks[table_name]

    if table_name not in oracle_pks:
        missing_in_oracle.append((table_name, expected_pk_name))
    else:
        oracle_pk_name = oracle_pks[table_name]['constraint_name']

        if oracle_pk_name == expected_pk_name:
            matches.append(table_name)
        else:
            mismatches.append({
                'table': table_name,
                'expected': expected_pk_name,
                'actual': oracle_pk_name,
                'columns': oracle_pks[table_name]['columns']
            })

# Verificar tablas en Oracle que no están en el archivo
for table_name in oracle_pks.keys():
    if table_name not in expected_pks:
        missing_in_file.append((table_name, oracle_pks[table_name]['constraint_name']))

# Mostrar resultados
print(Colors.success(f"PKs CORRECTAS: {len(matches)} tablas"))
print()

if mismatches:
    print(Colors.warning(f"PKs CON NOMBRE DIFERENTE: {len(mismatches)} tablas"))
    print("-" * 120)
    print(f"{'Tabla':<30} {'PK Esperada':<30} {'PK Actual':<30} {'Columnas'}")
    print("-" * 120)
    for m in mismatches[:20]:
        print(f"{m['table']:<30} {m['expected']:<30} {m['actual']:<30} {m['columns']}")
    if len(mismatches) > 20:
        print(f"... y {len(mismatches) - 20} más")
    print()

if missing_in_oracle:
    print(Colors.error(f"TABLAS EN ARCHIVO PERO NO EN ORACLE: {len(missing_in_oracle)}"))
    for table, pk in missing_in_oracle[:10]:
        print(f"  - {table} (PK esperada: {pk})")
    if len(missing_in_oracle) > 10:
        print(f"  ... y {len(missing_in_oracle) - 10} más")
    print()

if missing_in_file:
    print(Colors.warning(f"TABLAS EN ORACLE PERO NO EN ARCHIVO: {len(missing_in_file)}"))
    for table, pk in missing_in_file[:10]:
        print(f"  - {table} (PK: {pk})")
    if len(missing_in_file) > 10:
        print(f"  ... y {len(missing_in_file) - 10} más")
    print()

# Nota importante
if mismatches:
    print(Colors.warning("NOTA: Diferencias en nombres de PK no son críticas si las COLUMNAS son correctas."))
    print(Colors.warning("      Lo importante es que las COLUMNAS de la PK sean las correctas."))
    print()

# Ahora verificar las COLUMNAS de las PKs más importantes
print(Colors.header("=" * 120))
print(Colors.header("VERIFICACIÓN DE COLUMNAS DE PKs CRÍTICAS"))
print(Colors.header("=" * 120))
print()

# Tablas críticas para verificar
CRITICAL_TABLES = ['INV_INV', 'EVT_INV', 'EVT_LOC', 'EVT_INV_USAGE', 'INV_CURR_USAGE']

connection = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
cursor = connection.cursor()

for table_name in CRITICAL_TABLES:
    if table_name in oracle_pks:
        print(f"{table_name}:")
        print(f"  PK Name: {oracle_pks[table_name]['constraint_name']}")
        print(f"  Columns: {Colors.success(oracle_pks[table_name]['columns'])}")
        print()

cursor.close()
connection.close()

print(Colors.header("=" * 120))
print(Colors.header("VERIFICACIÓN COMPLETADA"))
print(Colors.header("=" * 120))
print()
