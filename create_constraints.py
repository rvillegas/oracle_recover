#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Crear PKs y FKs en Oracle - Con logging detallado
"""

import oracledb
import time
from datetime import datetime

DB_USER = "C##MAINTENIX"
DB_PASSWORD = "Maintenix2024"
DB_DSN = "localhost:1521/MXI_VIVA"
LOG_FILE = "constraints_creation.log"

log_file = None

def log(msg):
    global log_file
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {msg}"
    print(line, flush=True)
    if log_file:
        log_file.write(line + "\n")
        log_file.flush()

def parse_sql_file(filename):
    """Parse ALTER TABLE statements from SQL file"""
    with open(filename, 'r', encoding='utf-8') as f:
        content = f.read()

    statements = []
    parts = content.split('ALTER TABLE ')

    for part in parts[1:]:
        idx = part.find(';')
        if idx > 0:
            stmt = 'ALTER TABLE ' + part[:idx]
            stmt = ' '.join(stmt.split())
            statements.append(stmt)

    return statements

def execute_constraints(cursor, statements, constraint_type):
    """Execute constraint statements"""
    created = 0
    already_exists = 0
    failed = 0
    errors_by_code = {}

    for i, stmt in enumerate(statements):
        try:
            cursor.execute(stmt)
            created += 1
            if created % 100 == 0:
                log(f"  [OK] {created} {constraint_type}s creadas...")
        except oracledb.Error as e:
            error_code = e.args[0].code if e.args else 0

            # Already exists codes
            if error_code in [2260, 2261, 2264, 2275]:
                already_exists += 1
            else:
                failed += 1
                # Count errors by type
                if error_code not in errors_by_code:
                    errors_by_code[error_code] = 0
                errors_by_code[error_code] += 1

        if (i + 1) % 500 == 0:
            log(f"  >>> Progreso: {i+1}/{len(statements)} - {created} OK, {already_exists} exist, {failed} fail")

    return created, already_exists, failed, errors_by_code

def main():
    global log_file
    log_file = open(LOG_FILE, 'w', encoding='utf-8')

    log("=" * 70)
    log("CREACIÓN DE CONSTRAINTS (PKs y FKs)")
    log("=" * 70)

    # Conectar
    log(f"Conectando a {DB_DSN}...")
    conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    cursor = conn.cursor()
    log("[OK] Conectado")

    # Verificar estado actual
    cursor.execute("SELECT COUNT(*) FROM user_constraints WHERE constraint_type = 'P'")
    current_pks = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM user_constraints WHERE constraint_type = 'R'")
    current_fks = cursor.fetchone()[0]

    log(f"Estado actual: {current_pks} PKs, {current_fks} FKs")
    log("")

    # ===== PRIMARY KEYS =====
    log("=" * 50)
    log("PASO 1: Primary Keys")
    log("=" * 50)

    pk_stmts = parse_sql_file('generated_sql/02_create_primary_keys.sql')
    log(f"Encontradas: {len(pk_stmts)} PKs en archivo SQL")

    start = time.time()
    pk_created, pk_exists, pk_failed, pk_errors = execute_constraints(cursor, pk_stmts, "PK")
    conn.commit()
    pk_time = time.time() - start

    log(f"Resultado PKs: {pk_created} creadas, {pk_exists} ya existían, {pk_failed} fallidas ({pk_time:.1f}s)")
    if pk_errors:
        log("Errores más comunes:")
        for code, count in sorted(pk_errors.items(), key=lambda x: -x[1])[:5]:
            log(f"  ORA-{code:05d}: {count} ocurrencias")

    # ===== FOREIGN KEYS =====
    log("")
    log("=" * 50)
    log("PASO 2: Foreign Keys")
    log("=" * 50)

    fk_stmts = parse_sql_file('generated_sql/03_create_foreign_keys.sql')
    log(f"Encontradas: {len(fk_stmts)} FKs en archivo SQL")

    start = time.time()
    fk_created, fk_exists, fk_failed, fk_errors = execute_constraints(cursor, fk_stmts, "FK")
    conn.commit()
    fk_time = time.time() - start

    log(f"Resultado FKs: {fk_created} creadas, {fk_exists} ya existían, {fk_failed} fallidas ({fk_time:.1f}s)")
    if fk_errors:
        log("Errores más comunes:")
        for code, count in sorted(fk_errors.items(), key=lambda x: -x[1])[:5]:
            error_names = {
                2270: "no matching unique/primary key",
                942: "table or view does not exist",
                904: "invalid identifier",
                1735: "invalid ALTER TABLE option"
            }
            name = error_names.get(code, "unknown")
            log(f"  ORA-{code:05d}: {count} ({name})")

    # Verificar estado final
    cursor.execute("SELECT COUNT(*) FROM user_constraints WHERE constraint_type = 'P'")
    final_pks = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM user_constraints WHERE constraint_type = 'R'")
    final_fks = cursor.fetchone()[0]

    log("")
    log("=" * 70)
    log("RESUMEN FINAL")
    log("=" * 70)
    log(f"  PKs: {current_pks} -> {final_pks} (+{final_pks - current_pks})")
    log(f"  FKs: {current_fks} -> {final_fks} (+{final_fks - current_fks})")
    log(f"  Tiempo total: {pk_time + fk_time:.1f} segundos")

    conn.close()
    log("")
    log("[OK] Proceso completado")
    log_file.close()

if __name__ == "__main__":
    main()
