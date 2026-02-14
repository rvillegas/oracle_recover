#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Recarga completa de INV_INV con CSV corregido
"""

import subprocess
import os
import re
from colors import Colors

TABLE_NAME = "INV_INV"
CSV_FILE = "mxi_data/INV_INV.csv"
CTL_FILE = "data_load_scripts/INV_INV.ctl"
LOG_FILE = "data_load_logs/INV_INV_reload.log"
BAD_FILE = "data_load_logs/INV_INV_reload.bad"

print(Colors.header("=" * 120))
print(Colors.header(f"RECARGA COMPLETA DE {TABLE_NAME}"))
print(Colors.header("=" * 120))
print()

# Step 1: Deshabilitar FKs que referencian INV_INV
print(Colors.info("Paso 1: Deshabilitando foreign keys..."))
sql_disable_fks = """
DECLARE
BEGIN
    -- Deshabilitar FKs en tablas hijas que apuntan a INV_INV
    FOR fk IN (
        SELECT c.table_name, c.constraint_name
        FROM user_constraints c
        JOIN user_constraints r ON c.r_constraint_name = r.constraint_name
        WHERE r.table_name = 'INV_INV'
        AND c.constraint_type = 'R'
        AND c.status = 'ENABLED'
    ) LOOP
        EXECUTE IMMEDIATE 'ALTER TABLE ' || fk.table_name || ' DISABLE CONSTRAINT ' || fk.constraint_name;
        DBMS_OUTPUT.PUT_LINE('Disabled: ' || fk.table_name || '.' || fk.constraint_name);
    END LOOP;
END;
/
"""

cmd = ['sqlplus', '-S', 'system/sara1daniel@localhost:1521/MXI_VIVA']
result = subprocess.run(cmd, input=sql_disable_fks + '\nEXIT;', capture_output=True, text=True)

if result.returncode == 0:
    print(Colors.success("[OK] Foreign keys deshabilitadas"))
else:
    print(Colors.error(f"[ERROR] {result.stderr}"))
    print(result.stdout)
    exit(1)

print()

# Step 2: Eliminar datos existentes
print(Colors.info("Paso 2: Eliminando datos existentes..."))
sql_delete = f"DELETE FROM {TABLE_NAME}; COMMIT;"

result = subprocess.run(cmd, input=sql_delete + '\nEXIT;', capture_output=True, text=True)

if result.returncode == 0:
    print(Colors.success(f"[OK] Datos eliminados de {TABLE_NAME}"))
else:
    print(Colors.error(f"[ERROR] {result.stderr}"))
    exit(1)

print()

# Step 3: Cargar datos con CSV corregido
print(Colors.info("Paso 3: Cargando datos desde CSV corregido..."))
print()

sqlldr_cmd = [
    'sqlldr',
    'system/sara1daniel@localhost:1521/MXI_VIVA',
    f'control={CTL_FILE}',
    f'data={os.path.abspath(CSV_FILE)}',
    f'log={LOG_FILE}',
    f'bad={BAD_FILE}',
    'errors=999999',
    'skip=1'
]

try:
    result = subprocess.run(sqlldr_cmd, capture_output=True, text=True, timeout=600)

    if result.returncode <= 2:
        # Leer log para obtener resultados
        if os.path.exists(LOG_FILE):
            with open(LOG_FILE, 'r', encoding='utf-8', errors='ignore') as f:
                log_content = f.read()

            # Extraer registros cargados
            match = re.search(r'(\d+)\s+Rows successfully loaded', log_content)
            rows_loaded = int(match.group(1)) if match else 0

            # Extraer registros rechazados
            match = re.search(r'(\d+)\s+Rows not loaded due to data errors', log_content)
            rows_rejected = int(match.group(1)) if match else 0

            print(Colors.success(f"[OK] Registros cargados: {rows_loaded:,}"))
            if rows_rejected > 0:
                print(Colors.warning(f"[!] Registros rechazados: {rows_rejected:,}"))

                # Mostrar primeros errores
                if 'ORA-' in log_content:
                    errors = re.findall(r'(ORA-\d+:[^\n]+)', log_content)
                    if errors:
                        print()
                        print(Colors.error("Primeros errores encontrados:"))
                        for err in errors[:5]:
                            print(f"  - {err}")
        else:
            print(Colors.error(f"[ERROR] No se encontró el archivo de log: {LOG_FILE}"))
    else:
        print(Colors.error(f"[ERROR] sqlldr falló con código {result.returncode}"))
        print(result.stderr)

except subprocess.TimeoutExpired:
    print(Colors.error("[ERROR] Timeout (>600s)"))
    exit(1)
except Exception as e:
    print(Colors.error(f"[ERROR] Excepción: {e}"))
    exit(1)

print()

# Step 4: Rehabilitar FKs
print(Colors.info("Paso 4: Rehabilitando foreign keys..."))
sql_enable_fks = """
DECLARE
BEGIN
    -- Rehabilitar FKs en tablas hijas que apuntan a INV_INV
    FOR fk IN (
        SELECT c.table_name, c.constraint_name
        FROM user_constraints c
        JOIN user_constraints r ON c.r_constraint_name = r.constraint_name
        WHERE r.table_name = 'INV_INV'
        AND c.constraint_type = 'R'
        AND c.status = 'DISABLED'
    ) LOOP
        EXECUTE IMMEDIATE 'ALTER TABLE ' || fk.table_name || ' ENABLE NOVALIDATE CONSTRAINT ' || fk.constraint_name;
        DBMS_OUTPUT.PUT_LINE('Enabled: ' || fk.table_name || '.' || fk.constraint_name);
    END LOOP;
END;
/
"""

result = subprocess.run(cmd, input=sql_enable_fks + '\nEXIT;', capture_output=True, text=True)

if result.returncode == 0:
    print(Colors.success("[OK] Foreign keys rehabilitadas (NOVALIDATE)"))
else:
    print(Colors.warning(f"[!] Algunas FKs no se pudieron rehabilitar"))
    print(result.stdout)

print()

# Step 5: Verificar carga
print(Colors.info("Paso 5: Verificando carga..."))
sql_verify = f"SELECT COUNT(*) FROM {TABLE_NAME};"

result = subprocess.run(cmd, input="SET HEADING OFF\n" + sql_verify + '\nEXIT;', capture_output=True, text=True)

if result.returncode == 0:
    count = int(result.stdout.strip())
    expected = 169277
    pct = 100 * count / expected if expected > 0 else 0

    print(f"Registros en {TABLE_NAME}: {count:,} de {expected:,} ({pct:.1f}%)")

    if count == expected:
        print(Colors.success("[OK] Todos los registros cargados correctamente!"))
    elif count > 0:
        print(Colors.warning(f"[!] Carga parcial - faltan {expected - count:,} registros"))
    else:
        print(Colors.error("[XX] No se cargaron registros"))

print()
print(Colors.header("=" * 120))
print(Colors.header("RECARGA COMPLETADA"))
print(Colors.header("=" * 120))
print()
