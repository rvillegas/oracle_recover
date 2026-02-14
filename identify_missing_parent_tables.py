#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Identifica tablas padre faltantes que bloquean la carga de otras tablas
Analiza las FK y determina el orden de carga correcto
"""

import oracledb
import csv
from collections import defaultdict
from colors import Colors

# Configuración
DB_USER = "system"
DB_PASSWORD = "sara1daniel"
DB_DSN = "localhost:1521/MXI_VIVA"

print(Colors.header("=" * 120))
print(Colors.header("IDENTIFICACIÓN DE TABLAS PADRE FALTANTES"))
print(Colors.header("=" * 120))
print()

# Conectar a Oracle
print(Colors.info("Conectando a Oracle..."))
connection = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
cursor = connection.cursor()
print(Colors.success("[OK] Conectado"))
print()

# 1. Obtener todas las FK
print(Colors.info("1. Obteniendo Foreign Keys..."))

cursor.execute("""
    SELECT
        c.table_name as child_table,
        c.constraint_name,
        r.table_name as parent_table,
        r.constraint_name as parent_pk
    FROM user_constraints c
    JOIN user_constraints r ON c.r_constraint_name = r.constraint_name
    WHERE c.constraint_type = 'R'
    ORDER BY c.table_name, r.table_name
""")

fk_relationships = []
for row in cursor.fetchall():
    fk_relationships.append({
        'child': row[0],
        'child_fk': row[1],
        'parent': row[2],
        'parent_pk': row[3]
    })

print(Colors.success(f"[OK] {len(fk_relationships):,} Foreign Keys encontradas"))
print()

# 2. Obtener conteos de registros
print(Colors.info("2. Obteniendo conteo de registros..."))

cursor.execute("""
    SELECT table_name, num_rows
    FROM user_tables
    WHERE num_rows IS NOT NULL
    ORDER BY table_name
""")

table_counts = {}
for row in cursor.fetchall():
    table_counts[row[0]] = row[1] if row[1] else 0

print(Colors.success(f"[OK] {len(table_counts):,} tablas con estadísticas"))
print()

# 3. Identificar tablas con baja carga que bloquean otras
print(Colors.header("TABLAS CON BAJA CARGA QUE BLOQUEAN OTRAS:"))
print("-" * 120)

# Tablas críticas con problemas conocidos
CRITICAL_TABLES = {
    'INV_INV': 143782,      # 84.9% cargado, esperado ~169K
    'EVT_EVENT': 0,         # Recién creamos la PK
    'SCHED_STASK': 0,       # Probable padre de SCHED_LABOUR
    'EQP_ASSMBL_POS': 0,    # Bloquea 25K registros de INV_INV
}

# Agrupar FK por tabla hija
child_to_parents = defaultdict(list)
for fk in fk_relationships:
    child_to_parents[fk['child']].append(fk['parent'])

# Agrupar FK por tabla padre
parent_to_children = defaultdict(list)
for fk in fk_relationships:
    parent_to_children[fk['parent']].append(fk['child'])

print(f"{'Tabla Padre':<30} {'Registros':<15} {'Bloquea a':<60}")
print("-" * 120)

# Identificar tablas padre con pocos registros que bloquean muchas tablas
blocking_tables = []

for parent_table in sorted(parent_to_children.keys()):
    parent_count = table_counts.get(parent_table, 0)
    children = parent_to_children[parent_table]

    # Considerar como "bloqueante" si tiene pocos registros y muchas hijas
    if parent_count < 1000 and len(children) >= 3:
        blocking_tables.append({
            'table': parent_table,
            'count': parent_count,
            'blocks': len(children),
            'children': children[:5]  # Primeras 5 hijas
        })

# Ordenar por cantidad de tablas bloqueadas
blocking_tables.sort(key=lambda x: x['blocks'], reverse=True)

for item in blocking_tables[:20]:
    children_str = ', '.join(item['children'])
    if len(item['children']) < len(parent_to_children[item['table']]):
        children_str += f" ... (+{len(parent_to_children[item['table']]) - 5} más)"

    print(f"{item['table']:<30} {item['count']:>14,} {children_str}")

print()

# 4. Analizar dependencias de tablas específicas
print(Colors.header("DEPENDENCIAS DE TABLAS CRÍTICAS:"))
print("-" * 120)

TABLES_TO_ANALYZE = ['EVT_INV', 'SCHED_LABOUR', 'EVT_INV_USAGE']

for table_name in TABLES_TO_ANALYZE:
    if table_name in child_to_parents:
        parents = child_to_parents[table_name]

        print(f"\n{Colors.info(table_name)} depende de:")
        for parent in parents:
            parent_count = table_counts.get(parent, 0)
            status = Colors.success(f"{parent_count:>10,}") if parent_count > 1000 else Colors.error(f"{parent_count:>10,}")
            print(f"  - {parent:<30} {status} registros")

print()

# 5. Proponer orden de carga
print(Colors.header("ORDEN DE CARGA PROPUESTO:"))
print("-" * 120)
print()

# Calcular nivel de dependencia (cuántas tablas dependen de esta)
dependency_levels = {}
for table in table_counts.keys():
    children_count = len(parent_to_children.get(table, []))
    dependency_levels[table] = children_count

# Tablas sin dependencias o con pocas dependencias primero
print("PRIORIDAD ALTA (cargar primero):")
high_priority = []
for table, level in sorted(dependency_levels.items(), key=lambda x: x[1], reverse=True)[:30]:
    count = table_counts.get(table, 0)
    if count < 100 and level >= 5:  # Tablas con pocos datos que bloquean muchas
        high_priority.append((table, count, level))
        print(f"  {table:<30} {count:>10,} registros, bloquea {level:>3} tablas")

print()
print("TABLAS CRÍTICAS A COMPLETAR:")
critical_incomplete = [
    ('INV_INV', 143782, 169277, '84.9%'),
    ('EQP_ASSMBL_POS', table_counts.get('EQP_ASSMBL_POS', 0), '?', 'Bloquea 25K de INV_INV'),
]

for table, current, expected, note in critical_incomplete:
    print(f"  {table:<30} {current:>10,} / {expected:>10} ({note})")

print()

# Cerrar conexión
cursor.close()
connection.close()

print(Colors.header("=" * 120))
print(Colors.success("ANÁLISIS COMPLETADO"))
print(Colors.header("=" * 120))
print()
