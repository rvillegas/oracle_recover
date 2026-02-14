import oracledb
import os

# Configuración de la conexión
username = os.getenv('ORACLE_USER', 'system')
password = os.getenv('ORACLE_PASSWORD', 'Oradoc_db1')
dsn = os.getenv('ORACLE_DSN', 'localhost:1521/FREEPDB1')

print("=== Verificación de FK_TASKSTEP_SCHEDSTEP para SCHED_STEP con TASK_STEP_ID=215883 ===\n")

try:
    connection = oracledb.connect(user=username, password=password, dsn=dsn)
    cursor = connection.cursor()

    # Verificar el registro problemático en SCHED_STEP (error)
    print("1. Registro problemático en archivo de errores:")
    print("   SCHED_DB_ID=4030000, SCHED_ID=1315858, STEP_ID=1100882")
    print("   TASK_DB_ID=4030000, TASK_ID=126632, TASK_STEP_ID=215883\n")

    # Verificar si existe el registro padre en TASK_STEP
    print("2. Verificando si existe el registro padre en TASK_STEP (PK: 4030000, 126632, 215883):")
    cursor.execute("""
        SELECT TASK_DB_ID, TASK_ID, STEP_ID, STEP_ORD, SUBSTR(STEP_LDESC, 1, 50) AS STEP_LDESC
        FROM TASK_STEP
        WHERE TASK_DB_ID = 4030000
        AND TASK_ID = 126632
        AND STEP_ID = 215883
    """)

    row = cursor.fetchone()
    if row:
        print(f"   ✓ EXISTE: TASK_DB_ID={row[0]}, TASK_ID={row[1]}, STEP_ID={row[2]}, STEP_ORD={row[3]}")
        print(f"   STEP_LDESC: {row[4]}...")
    else:
        print("   ✗ NO EXISTE en la base de datos")

    print("\n3. Verificando si hay SCHED_STEP que referencian a este TASK_STEP:")
    cursor.execute("""
        SELECT SCHED_DB_ID, SCHED_ID, STEP_ID, TASK_DB_ID, TASK_ID, TASK_STEP_ID
        FROM SCHED_STEP
        WHERE TASK_DB_ID = 4030000
        AND TASK_ID = 126632
        AND TASK_STEP_ID = 215883
    """)

    rows = cursor.fetchall()
    if rows:
        print(f"   ✓ Se encontraron {len(rows)} registro(s) en SCHED_STEP que referencian a este TASK_STEP:")
        for r in rows[:5]:  # Mostrar solo los primeros 5
            print(f"     - SCHED: ({r[0]},{r[1]},{r[2]}) -> TASK_STEP: ({r[3]},{r[4]},{r[5]})")
    else:
        print("   ✗ NO hay registros en SCHED_STEP que referencien a este TASK_STEP")

    # Verificar la estructura de la FK
    print("\n4. Verificando la estructura de FK_TASKSTEP_SCHEDSTEP:")
    cursor.execute("""
        SELECT
            acc.constraint_name,
            acc.column_name,
            acc.position
        FROM all_cons_columns acc
        WHERE acc.constraint_name = 'FK_TASKSTEP_SCHEDSTEP'
        AND acc.owner = 'SYSTEM'
        ORDER BY acc.position
    """)

    fk_cols = cursor.fetchall()
    if fk_cols:
        print("   Columnas de la FK (tabla hija SCHED_STEP):")
        for col in fk_cols:
            print(f"     {col[2]}. {col[1]}")

    # Verificar la tabla padre
    cursor.execute("""
        SELECT
            ac.r_constraint_name,
            acc2.table_name,
            acc2.column_name,
            acc2.position
        FROM all_constraints ac
        JOIN all_cons_columns acc2 ON ac.r_constraint_name = acc2.constraint_name
            AND ac.r_owner = acc2.owner
        WHERE ac.constraint_name = 'FK_TASKSTEP_SCHEDSTEP'
        AND ac.owner = 'SYSTEM'
        ORDER BY acc2.position
    """)

    pk_cols = cursor.fetchall()
    if pk_cols:
        print(f"\n   Referencia a: {pk_cols[0][1]} (constraint: {pk_cols[0][0]})")
        print("   Columnas de la PK (tabla padre TASK_STEP):")
        for col in pk_cols:
            print(f"     {col[3]}. {col[2]}")

    print("\n5. Análisis del problema:")
    if not row:
        print("   ⚠ PROBLEMA IDENTIFICADO: El registro padre NO existe en TASK_STEP")
        print("   Posibles causas:")
        print("     a) TASK_STEP.csv no se ha cargado aún")
        print("     b) El registro de TASK_STEP también tuvo errores al cargarse")
        print("     c) El orden de carga es incorrecto (SCHED_STEP antes que TASK_STEP)")
    else:
        print("   ✓ El registro padre EXISTE en TASK_STEP")
        print("   La relación es CORRECTA: SCHED_STEP.TASK_STEP_ID -> TASK_STEP.STEP_ID")
        print("   El error debe ser por otro motivo (posiblemente orden de carga)")

    cursor.close()
    connection.close()

except oracledb.Error as e:
    print(f"Error de Oracle: {e}")
except Exception as e:
    print(f"Error: {e}")
