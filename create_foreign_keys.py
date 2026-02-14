#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Crear Foreign Keys en Oracle - Maneja errores individualmente
Con log visible en fk_creation.log
"""

import oracledb
import re
import time
from datetime import datetime

DB_USER = "C##MAINTENIX"
DB_PASSWORD = "Maintenix2024"
DB_DSN = "localhost:1521/MXI_VIVA"
LOG_FILE = "fk_creation.log"

log_file = None

def log(msg):
    global log_file
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {msg}"
    print(line, flush=True)
    if log_file:
        log_file.write(line + "\n")
        log_file.flush()

def main():
    global log_file
    log_file = open(LOG_FILE, 'w', encoding='utf-8')

    log("=" * 70)
    log("CREACIÓN DE FOREIGN KEYS")
    log("=" * 70)

    # Leer archivo SQL
    with open('generated_sql/03_create_foreign_keys.sql', 'r', encoding='utf-8') as f:
        content = f.read()

    # Reemplazar saltos de línea para hacer más fácil el parsing
    # Dividir por "ALTER TABLE" para obtener cada statement
    parts = content.split('ALTER TABLE ')

    statements = []
    for part in parts[1:]:  # Skip primero que es el header
        # Encontrar el fin del statement (;)
        idx = part.find(';')
        if idx > 0:
            stmt = 'ALTER TABLE ' + part[:idx+1]
            # Limpiar espacios extra
            stmt = ' '.join(stmt.split())
            statements.append(stmt)

    log(f"Foreign Keys encontradas: {len(statements)}")

    # Conectar
    log(f"Conectando a {DB_DSN}...")
    conn = oracledb.connect(user=DB_USER, password=DB_PASSWORD, dsn=DB_DSN)
    cursor = conn.cursor()
    log("[OK] Conectado")
    log("")

    created = 0
    failed = 0
    already_exists = 0
    errors = []
    start_time = time.time()

    for i, stmt in enumerate(statements):
        # Extraer nombre de constraint
        match = re.search(r'ADD CONSTRAINT\s+(\w+)', stmt)
        constraint_name = match.group(1) if match else f"FK_{i}"

        # Extraer nombre de tabla
        match = re.search(r'ALTER TABLE\s+(\w+)', stmt)
        table_name = match.group(1) if match else "UNKNOWN"

        try:
            cursor.execute(stmt)
            created += 1
            log(f"  [OK] {table_name}.{constraint_name}")
        except oracledb.Error as e:
            error_code = e.args[0].code if e.args else 0
            error_msg = str(e.args[0].message)[:80] if e.args else str(e)[:80]

            if error_code == 2275:  # ORA-02275: such a constraint already exists
                already_exists += 1
                log(f"  [--] {table_name}.{constraint_name} (ya existe)")
            elif error_code == 2264:  # ORA-02264: name already used
                already_exists += 1
                log(f"  [--] {table_name}.{constraint_name} (nombre usado)")
            else:
                failed += 1
                log(f"  [XX] {table_name}.{constraint_name}: {error_msg}")
                if len(errors) < 100:
                    errors.append((table_name, constraint_name, error_msg))

        # Progreso cada 100 FKs
        if (i + 1) % 100 == 0:
            elapsed = time.time() - start_time
            rate = (i + 1) / elapsed if elapsed > 0 else 0
            log(f"")
            log(f">>> Progreso: {i+1}/{len(statements)} ({rate:.0f}/seg) - {created} OK, {failed} FAIL")
            log(f"")

    conn.commit()
    elapsed = time.time() - start_time

    log("")
    log("=" * 70)
    log("RESUMEN")
    log("=" * 70)
    log(f"  Total procesadas:        {len(statements)}")
    log(f"  Foreign Keys creadas:    {created}")
    log(f"  Ya existían:             {already_exists}")
    log(f"  Fallidas:                {failed}")
    log(f"  Tiempo:                  {elapsed:.1f} segundos")

    if failed > 0 and errors:
        log("")
        log("Detalle de errores (primeros 20):")
        for table, name, err in errors[:20]:
            log(f"  - {table}.{name}: {err}")

    conn.close()
    log("")
    log("[OK] Proceso completado")
    log_file.close()

if __name__ == "__main__":
    main()
