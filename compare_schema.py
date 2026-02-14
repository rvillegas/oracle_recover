#!/usr/bin/env python3
"""
Compara el esquema actual de la base de datos con los archivos CSV de new_mxi
Genera un informe detallado de cambios necesarios
"""

import oracledb
import pandas as pd
from collections import defaultdict
import os

# Connection details
DB_USER = "system"
DB_PASSWORD = "sara1daniel"
DB_DSN = "localhost:1521/MXI_VIVA"
SCHEMA = "SYSTEM"

def get_current_tables(connection):
    """Get current tables from database"""
    query = """
    SELECT table_name
    FROM all_tables
    WHERE owner = :schema
    ORDER BY table_name
    """
    cursor = connection.cursor()
    cursor.execute(query, {'schema': SCHEMA})
    return set(row[0] for row in cursor.fetchall())

def get_current_columns(connection):
    """Get current columns from database"""
    query = """
    SELECT
        table_name,
        column_name,
        data_type,
        data_length,
        data_precision,
        data_scale,
        nullable
    FROM all_tab_columns
    WHERE owner = :schema
    ORDER BY table_name, column_id
    """
    cursor = connection.cursor()
    cursor.execute(query, {'schema': SCHEMA})

    columns = {}
    for row in cursor.fetchall():
        table_name = row[0]
        col_info = {
            'column_name': row[1],
            'data_type': row[2],
            'data_length': row[3],
            'data_precision': row[4],
            'data_scale': row[5],
            'nullable': row[6]
        }
        if table_name not in columns:
            columns[table_name] = {}
        columns[table_name][row[1]] = col_info

    return columns

def get_current_indexes(connection):
    """Get current indexes from database"""
    query = """
    SELECT
        i.table_name,
        i.index_name,
        i.uniqueness,
        ic.column_name,
        ic.column_position
    FROM all_indexes i
    JOIN all_ind_columns ic ON i.index_name = ic.index_name AND i.owner = ic.index_owner
    WHERE i.owner = :schema
    ORDER BY i.table_name, i.index_name, ic.column_position
    """
    cursor = connection.cursor()
    cursor.execute(query, {'schema': SCHEMA})

    indexes = defaultdict(lambda: defaultdict(list))
    for row in cursor.fetchall():
        table_name, index_name, uniqueness, col_name, col_pos = row
        indexes[table_name][index_name].append({
            'column': col_name,
            'position': col_pos,
            'unique': uniqueness == 'UNIQUE'
        })

    return indexes

def get_current_primary_keys(connection):
    """Get current primary keys from database"""
    query = """
    SELECT
        c.table_name,
        c.constraint_name,
        cc.column_name,
        cc.position
    FROM all_constraints c
    JOIN all_cons_columns cc ON c.constraint_name = cc.constraint_name AND c.owner = cc.owner
    WHERE c.owner = :schema
    AND c.constraint_type = 'P'
    ORDER BY c.table_name, c.constraint_name, cc.position
    """
    cursor = connection.cursor()
    cursor.execute(query, {'schema': SCHEMA})

    pks = defaultdict(lambda: {'name': None, 'columns': []})
    for row in cursor.fetchall():
        table_name, pk_name, col_name, position = row
        pks[table_name]['name'] = pk_name
        pks[table_name]['columns'].append((col_name, position))

    return pks

def get_current_foreign_keys(connection):
    """Get current foreign keys from database"""
    query = """
    SELECT
        c.table_name,
        c.constraint_name,
        cc.column_name,
        c.r_constraint_name,
        rc.table_name as r_table_name
    FROM all_constraints c
    JOIN all_cons_columns cc ON c.constraint_name = cc.constraint_name AND c.owner = cc.owner
    JOIN all_constraints rc ON c.r_constraint_name = rc.constraint_name AND c.r_owner = rc.owner
    WHERE c.owner = :schema
    AND c.constraint_type = 'R'
    ORDER BY c.table_name, c.constraint_name, cc.position
    """
    cursor = connection.cursor()
    cursor.execute(query, {'schema': SCHEMA})

    fks = defaultdict(lambda: defaultdict(lambda: {'columns': [], 'ref_table': None, 'ref_pk': None}))
    for row in cursor.fetchall():
        table_name, fk_name, col_name, ref_pk, ref_table = row
        fks[table_name][fk_name]['columns'].append(col_name)
        fks[table_name][fk_name]['ref_table'] = ref_table
        fks[table_name][fk_name]['ref_pk'] = ref_pk

    return fks

def load_csv_tables_columns(filepath):
    """Load tables and columns from CSV"""
    df = pd.read_csv(filepath, encoding='utf-8-sig')

    tables = set(df['TABLE_NAME'].unique())

    columns = {}
    for _, row in df.iterrows():
        table_name = row['TABLE_NAME']
        col_info = {
            'column_name': row['COLUMN_NAME'],
            'data_type': row['DATA_TYPE'],
            'data_length': row['DATA_LENGTH'],
            'data_precision': row['DATA_PRECISION'] if pd.notna(row['DATA_PRECISION']) else None,
            'data_scale': row['DATA_SCALE'] if pd.notna(row['DATA_SCALE']) else None,
            'nullable': row['NULLABLE']
        }
        if table_name not in columns:
            columns[table_name] = {}
        columns[table_name][row['COLUMN_NAME']] = col_info

    return tables, columns

def load_csv_indexes(filepath):
    """Load indexes from CSV"""
    df = pd.read_csv(filepath, encoding='utf-8-sig')

    indexes = defaultdict(lambda: defaultdict(list))
    for _, row in df.iterrows():
        table_name = row['TABLA']
        index_name = row['NOMBRE_INDICE']
        indexes[table_name][index_name].append({
            'column': row['COLUMNA'],
            'position': row['ORDEN_COLUMNA'],
            'unique': row['TIPO'] == 'UNIQUE'
        })

    return indexes

def load_csv_primary_keys(filepath):
    """Load primary keys from CSV"""
    df = pd.read_csv(filepath, encoding='utf-8-sig')

    pks = defaultdict(lambda: {'name': None, 'columns': []})
    for _, row in df.iterrows():
        table_name = row['TABLA']
        pks[table_name]['name'] = row['NOMBRE_PK']
        pks[table_name]['columns'].append((row['COLUMNA'], row['POSICION']))

    return pks

def load_csv_foreign_keys(filepath):
    """Load foreign keys from CSV"""
    df = pd.read_csv(filepath, encoding='utf-8-sig')

    fks = defaultdict(lambda: defaultdict(lambda: {'columns': [], 'ref_table': None, 'ref_pk': None}))
    for _, row in df.iterrows():
        table_name = row['TABLE_NAME']
        fk_name = row['CONSTRAINT_NAME']
        fks[table_name][fk_name]['columns'].append(row['COLUMN_NAME'])
        fks[table_name][fk_name]['ref_table'] = row['R_TABLE_NAME']
        fks[table_name][fk_name]['ref_pk'] = row['R_PK']

    return fks

def compare_columns(current_col, target_col):
    """Compare two column definitions"""
    differences = []

    if current_col['data_type'] != target_col['data_type']:
        differences.append(f"tipo: {current_col['data_type']} -> {target_col['data_type']}")

    if current_col['data_length'] != target_col['data_length']:
        differences.append(f"longitud: {current_col['data_length']} -> {target_col['data_length']}")

    # Compare precision/scale for NUMBER types
    if target_col['data_type'] == 'NUMBER':
        curr_prec = current_col.get('data_precision')
        tgt_prec = target_col.get('data_precision')
        if curr_prec != tgt_prec:
            differences.append(f"precision: {curr_prec} -> {tgt_prec}")

        curr_scale = current_col.get('data_scale')
        tgt_scale = target_col.get('data_scale')
        if curr_scale != tgt_scale:
            differences.append(f"escala: {curr_scale} -> {tgt_scale}")

    if current_col['nullable'] != target_col['nullable']:
        differences.append(f"nullable: {current_col['nullable']} -> {target_col['nullable']}")

    return differences

def main():
    print("=" * 100)
    print("INFORME DE COMPARACION DE ESQUEMA")
    print("Base de datos actual vs. Archivos CSV de new_mxi")
    print("=" * 100)

    # Connect to database
    print("\nConectando a la base de datos...")
    connection = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    print("OK - Conectado\n")

    # Load current state
    print("Cargando estado actual de la base de datos...")
    current_tables = get_current_tables(connection)
    current_columns = get_current_columns(connection)
    current_indexes = get_current_indexes(connection)
    current_pks = get_current_primary_keys(connection)
    current_fks = get_current_foreign_keys(connection)
    print(f"  - Tablas: {len(current_tables)}")
    print(f"  - Tablas con columnas: {len(current_columns)}")

    # Load target state from CSVs
    print("\nCargando estado objetivo desde CSVs...")
    target_tables, target_columns = load_csv_tables_columns('new_mxi/maintenix_fields_table.csv')
    target_indexes = load_csv_indexes('new_mxi/maintenix_indexes.csv')
    target_pks = load_csv_primary_keys('new_mxi/maintenix_primary_keys.csv')
    target_fks = load_csv_foreign_keys('new_mxi/maintenix_relations.csv')
    print(f"  - Tablas: {len(target_tables)}")
    print(f"  - Tablas con columnas: {len(target_columns)}")

    # Initialize report data
    report = {
        'tables_to_add': [],
        'tables_to_remove': [],
        'columns_to_add': [],
        'columns_to_remove': [],
        'columns_to_modify': [],
        'indexes_to_add': [],
        'indexes_to_remove': [],
        'pks_to_add': [],
        'pks_to_remove': [],
        'pks_to_modify': [],
        'fks_to_add': [],
        'fks_to_remove': []
    }

    # =========================================================================
    # COMPARE TABLES
    # =========================================================================
    print("\n" + "=" * 100)
    print("1. TABLAS")
    print("=" * 100)

    tables_to_add = target_tables - current_tables
    tables_to_remove = current_tables - target_tables

    report['tables_to_add'] = sorted(tables_to_add)
    report['tables_to_remove'] = sorted(tables_to_remove)

    print(f"\nTablas a AGREGAR: {len(tables_to_add)}")
    if tables_to_add:
        for t in sorted(tables_to_add)[:20]:
            print(f"  + {t}")
        if len(tables_to_add) > 20:
            print(f"  ... y {len(tables_to_add) - 20} mas")

    print(f"\nTablas a ELIMINAR: {len(tables_to_remove)}")
    if tables_to_remove:
        for t in sorted(tables_to_remove):
            print(f"  - {t}")

    # =========================================================================
    # COMPARE COLUMNS
    # =========================================================================
    print("\n" + "=" * 100)
    print("2. COLUMNAS")
    print("=" * 100)

    common_tables = current_tables & target_tables

    for table in sorted(common_tables):
        curr_cols = set(current_columns.get(table, {}).keys())
        tgt_cols = set(target_columns.get(table, {}).keys())

        cols_to_add = tgt_cols - curr_cols
        cols_to_remove = curr_cols - tgt_cols

        for col in cols_to_add:
            col_info = target_columns[table][col]
            report['columns_to_add'].append({
                'table': table,
                'column': col,
                'type': col_info['data_type'],
                'length': col_info['data_length'],
                'nullable': col_info['nullable']
            })

        for col in cols_to_remove:
            report['columns_to_remove'].append({
                'table': table,
                'column': col
            })

        # Check for modifications in existing columns
        common_cols = curr_cols & tgt_cols
        for col in common_cols:
            curr_col = current_columns[table][col]
            tgt_col = target_columns[table][col]
            diffs = compare_columns(curr_col, tgt_col)
            if diffs:
                report['columns_to_modify'].append({
                    'table': table,
                    'column': col,
                    'changes': diffs
                })

    print(f"\nColumnas a AGREGAR: {len(report['columns_to_add'])}")
    if report['columns_to_add']:
        for item in report['columns_to_add'][:30]:
            print(f"  + {item['table']}.{item['column']} ({item['type']})")
        if len(report['columns_to_add']) > 30:
            print(f"  ... y {len(report['columns_to_add']) - 30} mas")

    print(f"\nColumnas a ELIMINAR: {len(report['columns_to_remove'])}")
    if report['columns_to_remove']:
        for item in report['columns_to_remove']:
            print(f"  - {item['table']}.{item['column']}")

    print(f"\nColumnas a MODIFICAR: {len(report['columns_to_modify'])}")
    if report['columns_to_modify']:
        for item in report['columns_to_modify'][:30]:
            print(f"  ~ {item['table']}.{item['column']}: {', '.join(item['changes'])}")
        if len(report['columns_to_modify']) > 30:
            print(f"  ... y {len(report['columns_to_modify']) - 30} mas")

    # =========================================================================
    # COMPARE INDEXES
    # =========================================================================
    print("\n" + "=" * 100)
    print("3. INDICES")
    print("=" * 100)

    for table in sorted(common_tables):
        curr_idx = set(current_indexes.get(table, {}).keys())
        tgt_idx = set(target_indexes.get(table, {}).keys())

        idx_to_add = tgt_idx - curr_idx
        idx_to_remove = curr_idx - tgt_idx

        for idx in idx_to_add:
            cols = [c['column'] for c in sorted(target_indexes[table][idx], key=lambda x: x['position'])]
            report['indexes_to_add'].append({
                'table': table,
                'index': idx,
                'columns': cols,
                'unique': target_indexes[table][idx][0]['unique'] if target_indexes[table][idx] else False
            })

        for idx in idx_to_remove:
            report['indexes_to_remove'].append({
                'table': table,
                'index': idx
            })

    print(f"\nIndices a AGREGAR: {len(report['indexes_to_add'])}")
    if report['indexes_to_add']:
        for item in report['indexes_to_add'][:30]:
            unique_str = " (UNIQUE)" if item['unique'] else ""
            print(f"  + {item['table']}.{item['index']}{unique_str}: ({', '.join(item['columns'])})")
        if len(report['indexes_to_add']) > 30:
            print(f"  ... y {len(report['indexes_to_add']) - 30} mas")

    print(f"\nIndices a ELIMINAR: {len(report['indexes_to_remove'])}")
    if report['indexes_to_remove']:
        for item in report['indexes_to_remove'][:30]:
            print(f"  - {item['table']}.{item['index']}")
        if len(report['indexes_to_remove']) > 30:
            print(f"  ... y {len(report['indexes_to_remove']) - 30} mas")

    # =========================================================================
    # COMPARE PRIMARY KEYS
    # =========================================================================
    print("\n" + "=" * 100)
    print("4. CLAVES PRIMARIAS")
    print("=" * 100)

    for table in sorted(common_tables):
        curr_pk = current_pks.get(table)
        tgt_pk = target_pks.get(table)

        curr_pk_cols = sorted([c[0] for c in curr_pk['columns']]) if curr_pk and curr_pk['columns'] else []
        tgt_pk_cols = sorted([c[0] for c in tgt_pk['columns']]) if tgt_pk and tgt_pk['columns'] else []

        if not curr_pk_cols and tgt_pk_cols:
            report['pks_to_add'].append({
                'table': table,
                'pk_name': tgt_pk['name'],
                'columns': tgt_pk_cols
            })
        elif curr_pk_cols and not tgt_pk_cols:
            report['pks_to_remove'].append({
                'table': table,
                'pk_name': curr_pk['name']
            })
        elif curr_pk_cols != tgt_pk_cols:
            report['pks_to_modify'].append({
                'table': table,
                'current_pk': curr_pk['name'],
                'current_cols': curr_pk_cols,
                'target_pk': tgt_pk['name'],
                'target_cols': tgt_pk_cols
            })

    print(f"\nClaves primarias a AGREGAR: {len(report['pks_to_add'])}")
    if report['pks_to_add']:
        for item in report['pks_to_add']:
            print(f"  + {item['table']}.{item['pk_name']}: ({', '.join(item['columns'])})")

    print(f"\nClaves primarias a ELIMINAR: {len(report['pks_to_remove'])}")
    if report['pks_to_remove']:
        for item in report['pks_to_remove']:
            print(f"  - {item['table']}.{item['pk_name']}")

    print(f"\nClaves primarias a MODIFICAR: {len(report['pks_to_modify'])}")
    if report['pks_to_modify']:
        for item in report['pks_to_modify']:
            print(f"  ~ {item['table']}: ({', '.join(item['current_cols'])}) -> ({', '.join(item['target_cols'])})")

    # =========================================================================
    # COMPARE FOREIGN KEYS
    # =========================================================================
    print("\n" + "=" * 100)
    print("5. CLAVES FORANEAS (RELACIONES)")
    print("=" * 100)

    for table in sorted(common_tables):
        curr_fks_table = set(current_fks.get(table, {}).keys())
        tgt_fks_table = set(target_fks.get(table, {}).keys())

        fks_to_add = tgt_fks_table - curr_fks_table
        fks_to_remove = curr_fks_table - tgt_fks_table

        for fk in fks_to_add:
            fk_info = target_fks[table][fk]
            report['fks_to_add'].append({
                'table': table,
                'fk_name': fk,
                'columns': fk_info['columns'],
                'ref_table': fk_info['ref_table']
            })

        for fk in fks_to_remove:
            report['fks_to_remove'].append({
                'table': table,
                'fk_name': fk
            })

    print(f"\nClaves foraneas a AGREGAR: {len(report['fks_to_add'])}")
    if report['fks_to_add']:
        for item in report['fks_to_add'][:30]:
            print(f"  + {item['table']}.{item['fk_name']} -> {item['ref_table']}")
        if len(report['fks_to_add']) > 30:
            print(f"  ... y {len(report['fks_to_add']) - 30} mas")

    print(f"\nClaves foraneas a ELIMINAR: {len(report['fks_to_remove'])}")
    if report['fks_to_remove']:
        for item in report['fks_to_remove'][:30]:
            print(f"  - {item['table']}.{item['fk_name']}")
        if len(report['fks_to_remove']) > 30:
            print(f"  ... y {len(report['fks_to_remove']) - 30} mas")

    # =========================================================================
    # SUMMARY
    # =========================================================================
    print("\n" + "=" * 100)
    print("RESUMEN EJECUTIVO")
    print("=" * 100)

    print(f"""
TABLAS:
  - Agregar:    {len(report['tables_to_add']):>5}
  - Eliminar:   {len(report['tables_to_remove']):>5}

COLUMNAS:
  - Agregar:    {len(report['columns_to_add']):>5}
  - Eliminar:   {len(report['columns_to_remove']):>5}
  - Modificar:  {len(report['columns_to_modify']):>5}

INDICES:
  - Agregar:    {len(report['indexes_to_add']):>5}
  - Eliminar:   {len(report['indexes_to_remove']):>5}

CLAVES PRIMARIAS:
  - Agregar:    {len(report['pks_to_add']):>5}
  - Eliminar:   {len(report['pks_to_remove']):>5}
  - Modificar:  {len(report['pks_to_modify']):>5}

CLAVES FORANEAS:
  - Agregar:    {len(report['fks_to_add']):>5}
  - Eliminar:   {len(report['fks_to_remove']):>5}
""")

    # Highlight important deletions
    total_deletions = (len(report['tables_to_remove']) +
                      len(report['columns_to_remove']) +
                      len(report['indexes_to_remove']) +
                      len(report['pks_to_remove']) +
                      len(report['fks_to_remove']))

    if total_deletions > 0:
        print("=" * 100)
        print("ATENCION: ELEMENTOS A ELIMINAR")
        print("=" * 100)

        if report['tables_to_remove']:
            print(f"\nTABLAS A ELIMINAR ({len(report['tables_to_remove'])}):")
            for t in report['tables_to_remove']:
                print(f"  DROP TABLE {t};")

        if report['columns_to_remove']:
            print(f"\nCOLUMNAS A ELIMINAR ({len(report['columns_to_remove'])}):")
            for item in report['columns_to_remove']:
                print(f"  ALTER TABLE {item['table']} DROP COLUMN {item['column']};")

        if report['indexes_to_remove']:
            print(f"\nINDICES A ELIMINAR ({len(report['indexes_to_remove'])}):")
            for item in report['indexes_to_remove'][:50]:
                print(f"  DROP INDEX {item['index']};")
            if len(report['indexes_to_remove']) > 50:
                print(f"  ... y {len(report['indexes_to_remove']) - 50} mas")

        if report['pks_to_remove']:
            print(f"\nCLAVES PRIMARIAS A ELIMINAR ({len(report['pks_to_remove'])}):")
            for item in report['pks_to_remove']:
                print(f"  ALTER TABLE {item['table']} DROP CONSTRAINT {item['pk_name']};")

        if report['fks_to_remove']:
            print(f"\nCLAVES FORANEAS A ELIMINAR ({len(report['fks_to_remove'])}):")
            for item in report['fks_to_remove'][:50]:
                print(f"  ALTER TABLE {item['table']} DROP CONSTRAINT {item['fk_name']};")
            if len(report['fks_to_remove']) > 50:
                print(f"  ... y {len(report['fks_to_remove']) - 50} mas")

    connection.close()

    # Save report to file
    print("\n" + "=" * 100)
    print("Guardando informe detallado...")

    with open('INFORME_CAMBIOS_ESQUEMA.md', 'w', encoding='utf-8') as f:
        f.write("# Informe de Cambios de Esquema\n\n")
        f.write(f"**Fecha:** {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"**Base de datos:** {DB_DSN}\n")
        f.write(f"**Esquema:** {SCHEMA}\n\n")

        f.write("## Resumen\n\n")
        f.write(f"| Elemento | Agregar | Eliminar | Modificar |\n")
        f.write(f"|----------|---------|----------|----------|\n")
        f.write(f"| Tablas | {len(report['tables_to_add'])} | {len(report['tables_to_remove'])} | - |\n")
        f.write(f"| Columnas | {len(report['columns_to_add'])} | {len(report['columns_to_remove'])} | {len(report['columns_to_modify'])} |\n")
        f.write(f"| Indices | {len(report['indexes_to_add'])} | {len(report['indexes_to_remove'])} | - |\n")
        f.write(f"| PKs | {len(report['pks_to_add'])} | {len(report['pks_to_remove'])} | {len(report['pks_to_modify'])} |\n")
        f.write(f"| FKs | {len(report['fks_to_add'])} | {len(report['fks_to_remove'])} | - |\n\n")

        # Detailed sections
        if report['tables_to_remove']:
            f.write("## TABLAS A ELIMINAR\n\n")
            for t in report['tables_to_remove']:
                f.write(f"- `{t}`\n")
            f.write("\n")

        if report['columns_to_remove']:
            f.write("## COLUMNAS A ELIMINAR\n\n")
            for item in report['columns_to_remove']:
                f.write(f"- `{item['table']}.{item['column']}`\n")
            f.write("\n")

        if report['indexes_to_remove']:
            f.write("## INDICES A ELIMINAR\n\n")
            for item in report['indexes_to_remove']:
                f.write(f"- `{item['table']}.{item['index']}`\n")
            f.write("\n")

        if report['pks_to_remove']:
            f.write("## CLAVES PRIMARIAS A ELIMINAR\n\n")
            for item in report['pks_to_remove']:
                f.write(f"- `{item['table']}.{item['pk_name']}`\n")
            f.write("\n")

        if report['fks_to_remove']:
            f.write("## CLAVES FORANEAS A ELIMINAR\n\n")
            for item in report['fks_to_remove']:
                f.write(f"- `{item['table']}.{item['fk_name']}`\n")
            f.write("\n")

        if report['tables_to_add']:
            f.write("## TABLAS A AGREGAR\n\n")
            for t in report['tables_to_add']:
                f.write(f"- `{t}`\n")
            f.write("\n")

        if report['columns_to_add']:
            f.write("## COLUMNAS A AGREGAR\n\n")
            for item in report['columns_to_add']:
                f.write(f"- `{item['table']}.{item['column']}` ({item['type']})\n")
            f.write("\n")

        if report['columns_to_modify']:
            f.write("## COLUMNAS A MODIFICAR\n\n")
            for item in report['columns_to_modify']:
                f.write(f"- `{item['table']}.{item['column']}`: {', '.join(item['changes'])}\n")
            f.write("\n")

    print("Informe guardado en: INFORME_CAMBIOS_ESQUEMA.md")
    print("=" * 100)

    return report

if __name__ == "__main__":
    main()
