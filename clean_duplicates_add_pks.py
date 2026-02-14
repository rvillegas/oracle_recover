#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Limpiar duplicados y agregar PKs a las 6 tablas pendientes
"""

import oracledb
from datetime import datetime

DB_USER = "C##MAINTENIX"
DB_PASSWORD = "Maintenix2024"
DB_DSN = "localhost:1521/MXI_VIVA"

# Tablas con duplicados y sus PKs correctas
TABLES_TO_FIX = {
    "MT_ENH_PART_SEARCH": ["EQP_PART_NO_PART_NO_DB_ID", "EQP_PART_NO_PART_NO_ID"],
    "MT_INV_AC_AUTHORITY": ["INV_NO_DB_ID", "INV_NO_ID", "HR_DB_ID", "HR_ID"],
    "ORG_SUBORG_CACHE": ["ORG_DB_ID", "ORG_ID", "SUB_ORG_DB_ID", "SUB_ORG_ID"],
    "UTL_CACHE": ["ROOT_NODE_NAME", "NODE_NAME"],
    "UTL_ERROR_LOG": ["SOURCE_SDESC", "LOG_DT", "ERROR_CD"],  # Combination for uniqueness
    "UTL_USER_PASSWORD": ["USER_ID", "PASSWORD", "CHANGED_DT"],
}

def log(msg):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {msg}", flush=True)

def clean_duplicates(cursor, table, pk_cols):
    """Eliminar duplicados manteniendo una fila por cada combinación de PK"""
    col_list = ", ".join(pk_cols)

    # Contar duplicados
    sql_count = f"""
        SELECT COUNT(*) FROM (
            SELECT {col_list}, COUNT(*) as cnt
            FROM {table}
            GROUP BY {col_list}
            HAVING COUNT(*) > 1
        )
    """
    try:
        cursor.execute(sql_count)
        dup_groups = cursor.fetchone()[0]
    except Exception as e:
        log(f"  Error contando duplicados: {e}")
        return 0, 0

    if dup_groups == 0:
        return 0, 0

    # Contar filas antes
    cursor.execute(f"SELECT COUNT(*) FROM {table}")
    before = cursor.fetchone()[0]

    # Eliminar duplicados usando ROWID
    sql_delete = f"""
        DELETE FROM {table}
        WHERE ROWID NOT IN (
            SELECT MIN(ROWID)
            FROM {table}
            GROUP BY {col_list}
        )
    """
    try:
        cursor.execute(sql_delete)
        deleted = cursor.rowcount
    except Exception as e:
        log(f"  Error eliminando duplicados: {e}")
        return 0, 0

    return dup_groups, deleted

def main():
    log("=" * 70)
    log("LIMPIEZA DE DUPLICADOS Y CREACIÓN DE PKs")
    log("=" * 70)

    conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    cursor = conn.cursor()

    total_deleted = 0
    pks_created = 0

    for table, pk_cols in TABLES_TO_FIX.items():
        log(f"\n{table}:")

        # Contar antes
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        before = cursor.fetchone()[0]
        log(f"  Filas antes: {before:,}")

        # Limpiar duplicados
        dup_groups, deleted = clean_duplicates(cursor, table, pk_cols)
        if deleted > 0:
            log(f"  Grupos duplicados: {dup_groups}")
            log(f"  Filas eliminadas: {deleted:,}")
            total_deleted += deleted
            conn.commit()

        # Contar después
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        after = cursor.fetchone()[0]
        log(f"  Filas después: {after:,}")

        # Intentar crear PK
        col_list = ", ".join(pk_cols)
        pk_name = f"PK_{table}"
        stmt = f"ALTER TABLE {table} ADD CONSTRAINT {pk_name} PRIMARY KEY ({col_list})"

        try:
            cursor.execute(stmt)
            conn.commit()
            log(f"  [OK] PK creada: {pk_name} ({col_list})")
            pks_created += 1
        except oracledb.Error as e:
            code = e.args[0].code if e.args else 0
            msg = str(e.args[0].message)[:80] if e.args else str(e)[:80]
            if code in [2260, 2261, 2264]:
                log(f"  [--] PK ya existe")
            elif code == 2437:
                log(f"  [!!] Aún hay duplicados - ajustar columnas PK")
            else:
                log(f"  [XX] Error: {msg}")

    # Resumen
    log("")
    log("=" * 70)
    log("RESUMEN")
    log("=" * 70)
    log(f"  Filas duplicadas eliminadas: {total_deleted:,}")
    log(f"  PKs creadas: {pks_created}")

    # Verificar total de PKs
    cursor.execute("SELECT COUNT(*) FROM user_constraints WHERE constraint_type = 'P'")
    total_pks = cursor.fetchone()[0]
    log(f"  Total PKs en BD: {total_pks}")

    conn.close()

if __name__ == "__main__":
    main()
