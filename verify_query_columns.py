#!/usr/bin/env python3
"""
Verifica que las columnas referenciadas en la query optimizada existan en las tablas correctas.
Identifica campos que necesitan corrección.
"""

import oracledb
import os
import re

# Configuración
DB_USER = os.getenv('ORACLE_USER', 'system')
DB_PASSWORD = os.getenv('ORACLE_PASSWORD', 'sara1daniel')
DB_DSN = os.getenv('ORACLE_DSN', 'localhost:1521/MXI_VIVA')

# Columnas a verificar de la query optimizada
COLUMNS_TO_CHECK = [
    ('SCHED_LABOUR_ROLE', 'LABOUR_SKILL_CD'),
    ('SCHED_LABOUR_ROLE', 'LABOUR_ROLE_TYPE_CD'),
    ('SCHED_STASK', 'BARCODE_SDESC'),
    ('SCHED_STASK', 'TASK_CLASS_CD'),
    ('SCHED_STASK', 'ORIG_PART_NO_DB_ID'),
    ('SCHED_STASK', 'ORIG_PART_NO_ID'),
    ('SCHED_STASK', 'FAULT_DB_ID'),
    ('SCHED_STASK', 'FAULT_ID'),
    ('SCHED_WP', 'WO_REF_SDESC'),
    ('SCHED_WP', 'SCHED_DB_ID'),
    ('SCHED_WP', 'SCHED_ID'),
    ('EVT_EVENT', 'EVENT_SDESC'),
    ('EVT_EVENT', 'EVENT_TYPE_CD'),
    ('EVT_EVENT', 'HIST_BOOL'),
    ('EVT_EVENT', 'ACTUAL_START_DT'),
    ('EVT_EVENT', 'EVENT_DT'),
    ('EVT_EVENT', 'SCHED_PRIORITY_CD'),
    ('EVT_STAGE', 'EVENT_ID'),
    ('EVT_STAGE', 'EVENT_DB_ID'),
    ('EVT_STAGE', 'SYSTEM_BOOL'),
    ('EVT_STAGE', 'STAGE_DT'),
    ('EVT_STAGE', 'STAGE_NOTE'),
    ('SCHED_PART', 'SCHED_DB_ID'),
    ('SCHED_PART', 'SCHED_ID'),
    ('SCHED_PART', 'SCHED_PART_ID'),
    ('SCHED_PART', 'SCHED_QT'),
    ('EQP_PART_NO', 'PART_NO_DB_ID'),
    ('EQP_PART_NO', 'PART_NO_ID'),
    ('EQP_PART_NO', 'PART_NO_SDESC'),
    ('SCHED_ACTION', 'SCHED_DB_ID'),
    ('SCHED_ACTION', 'SCHED_ID'),
    ('SCHED_ACTION', 'ACTION_DT'),
    ('SCHED_ACTION', 'ACTION_LDESC'),
    ('SD_FAULT', 'FAULT_DB_ID'),
    ('SD_FAULT', 'FAULT_ID'),
    ('SD_FAULT', 'FAULT_SDESC'),
]

def get_table_columns(connection, table_name):
    """Obtiene todas las columnas de una tabla"""
    cursor = connection.cursor()
    cursor.execute("""
        SELECT column_name, data_type
        FROM user_tab_columns
        WHERE table_name = :1
        ORDER BY column_id
    """, [table_name.upper()])

    columns = {row[0]: row[1] for row in cursor.fetchall()}
    cursor.close()
    return columns

def find_column_in_related_tables(connection, column_name, original_table):
    """Busca una columna en tablas relacionadas por FK"""
    cursor = connection.cursor()

    # Buscar la columna en todas las tablas del esquema
    cursor.execute("""
        SELECT table_name
        FROM user_tab_columns
        WHERE column_name = :1
        ORDER BY table_name
    """, [column_name.upper()])

    tables_with_column = [row[0] for row in cursor.fetchall()]
    cursor.close()

    return tables_with_column

def main():
    print("=" * 100)
    print("VERIFICACIÓN DE COLUMNAS EN QUERY OPTIMIZADA")
    print("=" * 100)
    print()

    try:
        connection = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)

        errors = []
        corrections = {}

        for table_name, column_name in COLUMNS_TO_CHECK:
            columns = get_table_columns(connection, table_name)

            if column_name not in columns:
                # No existe en la tabla especificada
                print(f"[X] {table_name}.{column_name} - NO EXISTE")

                # Buscar en qué tablas existe
                tables_with_column = find_column_in_related_tables(connection, column_name, table_name)

                if tables_with_column:
                    print(f"   [i] Encontrada en: {', '.join(tables_with_column[:5])}")
                    errors.append((table_name, column_name, tables_with_column))
                else:
                    print(f"   [!] No encontrada en ninguna tabla")
                print()
            else:
                print(f"[OK] {table_name}.{column_name} - OK ({columns[column_name]})")

        print()
        print("=" * 100)
        print("RESUMEN DE ERRORES Y CORRECCIONES SUGERIDAS")
        print("=" * 100)
        print()

        if errors:
            for orig_table, column, found_tables in errors:
                print(f"[X] {orig_table}.{column}")
                print(f"   Cambiar a una de estas opciones:")
                for ft in found_tables[:3]:
                    print(f"   -> {ft}.{column}")
                print()
        else:
            print("[OK] Todas las columnas verificadas existen en las tablas correctas")

        connection.close()

    except oracledb.Error as e:
        error_obj, = e.args
        print(f"Error de Oracle: {error_obj.message}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == '__main__':
    main()
