#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Corrige la PRIMARY KEY de INV_INV
Actual: (ASSMBL_INV_NO_DB_ID, ASSMBL_INV_NO_ID)
Correcta: (INV_NO_DB_ID, INV_NO_ID)
"""

import subprocess
from colors import Colors

print(Colors.header("=" * 120))
print(Colors.header("CORREGIR PRIMARY KEY DE INV_INV"))
print(Colors.header("=" * 120))
print()

# Paso 1: Deshabilitar FKs que apuntan a INV_INV
print(Colors.info("Paso 1: Deshabilitando foreign keys que referencian INV_INV..."))

sql_disable_fks = """
SET SERVEROUTPUT ON
DECLARE
    v_count NUMBER := 0;
BEGIN
    FOR fk IN (
        SELECT c.table_name, c.constraint_name
        FROM user_constraints c
        JOIN user_constraints r ON c.r_constraint_name = r.constraint_name
        WHERE r.table_name = 'INV_INV'
        AND c.constraint_type = 'R'
        AND c.status = 'ENABLED'
    ) LOOP
        EXECUTE IMMEDIATE 'ALTER TABLE ' || fk.table_name || ' DISABLE CONSTRAINT ' || fk.constraint_name;
        v_count := v_count + 1;
        DBMS_OUTPUT.PUT_LINE('Disabled: ' || fk.table_name || '.' || fk.constraint_name);
    END LOOP;

    DBMS_OUTPUT.PUT_LINE('Total FKs disabled: ' || v_count);
END;
/
"""

cmd = ['sqlplus', '-S', 'system/sara1daniel@localhost:1521/MXI_VIVA']
result = subprocess.run(cmd, input=sql_disable_fks + '\nEXIT;', capture_output=True, text=True)

if result.returncode == 0:
    print(Colors.success("[OK] Foreign keys deshabilitadas"))
    if 'Total FKs disabled:' in result.stdout:
        print(Colors.dim(f"  {result.stdout.split('Total FKs disabled:')[1].split()[0]} FKs deshabilitadas"))
else:
    print(Colors.error(f"[ERROR] {result.stderr}"))
    exit(1)

print()

# Paso 2: Eliminar la PK incorrecta
print(Colors.info("Paso 2: Eliminando PRIMARY KEY incorrecta..."))

sql_drop_pk = """
ALTER TABLE INV_INV DROP CONSTRAINT PK_INV_INV;
"""

result = subprocess.run(cmd, input=sql_drop_pk + '\nEXIT;', capture_output=True, text=True)

if result.returncode == 0:
    print(Colors.success("[OK] PRIMARY KEY eliminada"))
else:
    print(Colors.error(f"[ERROR] {result.stderr}"))
    exit(1)

print()

# Paso 3: Crear la PK correcta
print(Colors.info("Paso 3: Creando PRIMARY KEY correcta (INV_NO_DB_ID, INV_NO_ID)..."))

sql_create_pk = """
ALTER TABLE INV_INV
ADD CONSTRAINT PK_INV_INV PRIMARY KEY (INV_NO_DB_ID, INV_NO_ID);
"""

result = subprocess.run(cmd, input=sql_create_pk + '\nEXIT;', capture_output=True, text=True)

if result.returncode == 0:
    print(Colors.success("[OK] PRIMARY KEY creada correctamente"))
else:
    print(Colors.error(f"[ERROR] {result.stderr}"))
    print(result.stdout)
    exit(1)

print()

# Paso 4: Limpiar datos existentes (para poder cargar los CSV correctamente)
print(Colors.info("Paso 4: Limpiando datos existentes de INV_INV..."))

sql_delete = "DELETE FROM INV_INV; COMMIT;"

result = subprocess.run(cmd, input=sql_delete + '\nEXIT;', capture_output=True, text=True)

if result.returncode == 0:
    print(Colors.success("[OK] Datos eliminados"))
else:
    print(Colors.error(f"[ERROR] {result.stderr}"))

print()

# Paso 5: Rehabilitar FKs (NOVALIDATE ya que no hay datos todavía)
print(Colors.info("Paso 5: Rehabilitando foreign keys..."))

sql_enable_fks = """
SET SERVEROUTPUT ON
DECLARE
    v_count NUMBER := 0;
    v_errors NUMBER := 0;
BEGIN
    FOR fk IN (
        SELECT c.table_name, c.constraint_name
        FROM user_constraints c
        JOIN user_constraints r ON c.r_constraint_name = r.constraint_name
        WHERE r.table_name = 'INV_INV'
        AND c.constraint_type = 'R'
        AND c.status = 'DISABLED'
    ) LOOP
        BEGIN
            EXECUTE IMMEDIATE 'ALTER TABLE ' || fk.table_name || ' ENABLE NOVALIDATE CONSTRAINT ' || fk.constraint_name;
            v_count := v_count + 1;
            DBMS_OUTPUT.PUT_LINE('Enabled: ' || fk.table_name || '.' || fk.constraint_name);
        EXCEPTION
            WHEN OTHERS THEN
                v_errors := v_errors + 1;
                DBMS_OUTPUT.PUT_LINE('Error enabling: ' || fk.table_name || '.' || fk.constraint_name || ' - ' || SQLERRM);
        END;
    END LOOP;

    DBMS_OUTPUT.PUT_LINE('Total FKs enabled: ' || v_count);
    IF v_errors > 0 THEN
        DBMS_OUTPUT.PUT_LINE('Errors: ' || v_errors);
    END IF;
END;
/
"""

result = subprocess.run(cmd, input=sql_enable_fks + '\nEXIT;', capture_output=True, text=True)

if result.returncode == 0:
    print(Colors.success("[OK] Foreign keys rehabilitadas (NOVALIDATE)"))
    if 'Total FKs enabled:' in result.stdout:
        print(Colors.dim(f"  {result.stdout.split('Total FKs enabled:')[1].split()[0]} FKs rehabilitadas"))
else:
    print(Colors.warning("[!] Algunas FKs no se pudieron rehabilitar"))
    print(result.stdout)

print()

# Verificar la nueva PK
print(Colors.info("Verificando la nueva PRIMARY KEY..."))

sql_verify = """
SET HEADING OFF
SELECT c.constraint_name || ': (' ||
       LISTAGG(cc.column_name, ', ') WITHIN GROUP (ORDER BY cc.position) || ')'
FROM user_constraints c
JOIN user_cons_columns cc ON c.constraint_name = cc.constraint_name
WHERE c.table_name = 'INV_INV'
AND c.constraint_type = 'P'
GROUP BY c.constraint_name;
"""

result = subprocess.run(cmd, input=sql_verify + '\nEXIT;', capture_output=True, text=True)

if result.returncode == 0:
    pk_info = result.stdout.strip()
    print(Colors.success(f"[OK] {pk_info}"))

print()
print(Colors.header("=" * 120))
print(Colors.header("PRIMARY KEY CORREGIDA EXITOSAMENTE"))
print(Colors.header("=" * 120))
print()
print("La tabla INV_INV ahora tiene la PRIMARY KEY correcta:")
print(Colors.success("  PRIMARY KEY (INV_NO_DB_ID, INV_NO_ID)"))
print()
print("Siguiente paso:")
print("  Ejecutar: python reload_inv_inv.py")
print("  Esto cargará los 169,277 registros correctamente")
print()
