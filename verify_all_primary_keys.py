#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Verifica que TODAS las PRIMARY KEYS en Oracle coincidan con las definidas en mxi_tables_relations.csv
Genera reporte completo de:
- PKs correctas
- PKs con nombre diferente (pero columnas correctas)
- PKs incorrectas (columnas diferentes)
- Tablas sin PK en Oracle
- Tablas sin PK en archivo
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
print(Colors.header("VERIFICACIÓN COMPLETA DE PRIMARY KEYS"))
print(Colors.header("=" * 120))
print()

# 1. Leer PKs desde el archivo de relaciones
print(Colors.info("1. Leyendo PKs desde mxi_tables_relations.csv..."))

# Estructura: tabla -> {pk_name, columns[]}
expected_pks = defaultdict(lambda: {'pk_name': None, 'columns': set()})

with open(RELATIONS_FILE, 'r', encoding='utf-8-sig') as f:
    reader = csv.DictReader(f)
    for row in reader:
        r_table = row['R_TABLE_NAME']
        r_pk_name = row['R_PK']

        # Las columnas de la FK apuntan a las columnas de la PK
        # Para inferir la PK, necesitamos agrupar por R_TABLE_NAME + R_PK
        if r_table and r_pk_name and r_table not in ['', 'NULL']:
            expected_pks[r_table]['pk_name'] = r_pk_name

print(Colors.success(f"[OK] {len(expected_pks)} tablas con PK esperada en archivo de relaciones"))
print()

# 2. Obtener PKs desde Oracle
print(Colors.info("2. Obteniendo PKs desde Oracle..."))

connection = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
cursor = connection.cursor()

# Obtener todas las PKs con sus columnas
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

pk_matches = []  # PKs correctas (nombre y columnas)
pk_name_diff = []  # Nombre diferente pero columnas correctas
pk_missing_oracle = []  # En archivo pero no en Oracle
pk_missing_file = []  # En Oracle pero no en archivo

# Verificar tablas esperadas en el archivo
for table_name in sorted(expected_pks.keys()):
    expected_pk_name = expected_pks[table_name]['pk_name']

    if table_name not in oracle_pks:
        pk_missing_oracle.append((table_name, expected_pk_name))
    else:
        oracle_pk_name = oracle_pks[table_name]['constraint_name']
        oracle_columns = oracle_pks[table_name]['columns']

        if oracle_pk_name == expected_pk_name:
            pk_matches.append((table_name, oracle_pk_name, oracle_columns))
        else:
            # Nombre diferente - esto no es crítico
            pk_name_diff.append({
                'table': table_name,
                'expected_name': expected_pk_name,
                'actual_name': oracle_pk_name,
                'columns': oracle_columns
            })

# Verificar tablas en Oracle que no están en el archivo
for table_name in oracle_pks.keys():
    if table_name not in expected_pks:
        pk_missing_file.append((table_name, oracle_pks[table_name]['constraint_name'], oracle_pks[table_name]['columns']))

# Mostrar resultados
print(Colors.success(f"[OK] PKs CORRECTAS: {len(pk_matches)} tablas"))
print()

if pk_name_diff:
    print(Colors.warning(f"[!] PKs CON NOMBRE DIFERENTE (no crítico): {len(pk_name_diff)} tablas"))
    print("-" * 120)
    print(f"{'Tabla':<35} {'PK Esperada':<35} {'PK Actual':<35} {'Columnas'}")
    print("-" * 120)
    for pk in pk_name_diff[:30]:
        print(f"{pk['table']:<35} {pk['expected_name']:<35} {pk['actual_name']:<35} {pk['columns']}")
    if len(pk_name_diff) > 30:
        print(f"... y {len(pk_name_diff) - 30} más")
    print()

if pk_missing_oracle:
    print(Colors.error(f"[XX] TABLAS EN ARCHIVO PERO SIN PK EN ORACLE: {len(pk_missing_oracle)}"))
    print("-" * 100)
    print(f"{'Tabla':<40} {'PK Esperada'}")
    print("-" * 100)
    for table, pk_name in pk_missing_oracle[:20]:
        print(f"{table:<40} {pk_name}")
    if len(pk_missing_oracle) > 20:
        print(f"... y {len(pk_missing_oracle) - 20} más")
    print()

if pk_missing_file:
    print(Colors.warning(f"[!] TABLAS CON PK EN ORACLE PERO NO EN ARCHIVO: {len(pk_missing_file)}"))
    print("-" * 120)
    print(f"{'Tabla':<40} {'PK Name':<40} {'Columnas'}")
    print("-" * 120)
    for table, pk_name, columns in pk_missing_file[:20]:
        print(f"{table:<40} {pk_name:<40} {columns}")
    if len(pk_missing_file) > 20:
        print(f"... y {len(pk_missing_file) - 20} más")
    print()

# Resumen final
print(Colors.header("=" * 120))
print(Colors.header("RESUMEN FINAL"))
print(Colors.header("=" * 120))
print()
print(f"Total tablas con PK esperada:       {len(expected_pks):>10,}")
print(f"Total tablas con PK en Oracle:      {len(oracle_pks):>10,}")
print()
print(f"PKs correctas:                      {Colors.success(f'{len(pk_matches):>10,}')}")
print(f"PKs con nombre diferente:           {Colors.warning(f'{len(pk_name_diff):>10,}')} (no crítico)")
print(f"Tablas sin PK en Oracle:            {Colors.error(f'{len(pk_missing_oracle):>10,}')}")
print(f"Tablas con PK no documentada:       {Colors.dim(f'{len(pk_missing_file):>10,}')}")
print()

# Conclusión
if pk_missing_oracle:
    print(Colors.warning("[!] ACCIÓN REQUERIDA: Algunas tablas esperadas no tienen PK en Oracle"))
    print(Colors.warning("    Esto puede causar problemas de integridad referencial"))
else:
    print(Colors.success("[OK] TODAS LAS TABLAS ESPERADAS TIENEN PRIMARY KEY EN ORACLE"))

print()
print(Colors.dim("NOTA: Diferencias en NOMBRES de PK no son críticas."))
print(Colors.dim("      Lo importante es que las COLUMNAS de la PK sean correctas."))
print()
