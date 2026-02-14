import oracledb
import os

# Configuración de la conexión
username = os.getenv('ORACLE_USER', 'system')
password = os.getenv('ORACLE_PASSWORD', 'sara1daniel')
dsn = os.getenv('ORACLE_DSN', 'localhost:1521/MXI_VIVA')

print("=" * 80)
print("VERIFICACIÓN Y CORRECCIÓN DE FK_TASKSTEP_SCHEDSTEP")
print("=" * 80)
print()

try:
    connection = oracledb.connect(user=username, password=password, dsn=dsn)
    cursor = connection.cursor()

    # 1. Verificar la definición actual de la FK
    print("1. DEFINICIÓN ACTUAL DE FK_TASKSTEP_SCHEDSTEP:")
    print("-" * 80)

    cursor.execute("""
        SELECT constraint_name, constraint_type, table_name, r_constraint_name
        FROM user_constraints
        WHERE constraint_name = 'FK_TASKSTEP_SCHEDSTEP'
    """)

    fk_info = cursor.fetchone()
    if fk_info:
        print(f"   Constraint: {fk_info[0]}")
        print(f"   Tipo: {fk_info[1]}")
        print(f"   Tabla: {fk_info[2]}")
        print(f"   Referencia a: {fk_info[3]}")
    else:
        print("   [!] FK_TASKSTEP_SCHEDSTEP no existe")

    # 2. Ver las columnas de la FK (tabla hija SCHED_STEP)
    print()
    print("2. COLUMNAS DE LA FK (tabla hija SCHED_STEP):")
    print("-" * 80)

    cursor.execute("""
        SELECT column_name, position
        FROM user_cons_columns
        WHERE constraint_name = 'FK_TASKSTEP_SCHEDSTEP'
        ORDER BY position
    """)

    fk_columns = cursor.fetchall()
    for col in fk_columns:
        print(f"   {col[1]}. {col[0]}")

    # 3. Ver las columnas de la PK de TASK_STEP (tabla padre)
    print()
    print("3. COLUMNAS DE LA PK (tabla padre TASK_STEP):")
    print("-" * 80)

    cursor.execute("""
        SELECT column_name, position
        FROM user_cons_columns
        WHERE constraint_name = 'PK_TASK_STEP'
        ORDER BY position
    """)

    pk_columns = cursor.fetchall()
    for col in pk_columns:
        print(f"   {col[1]}. {col[0]}")

    # 4. Verificar el mapeo exacto
    print()
    print("4. MAPEO EXACTO DE LA FK:")
    print("-" * 80)

    cursor.execute("""
        SELECT
            fk.column_name AS fk_column,
            fk.position,
            pk.column_name AS pk_column
        FROM user_cons_columns fk
        JOIN user_constraints c ON fk.constraint_name = c.constraint_name
        JOIN user_cons_columns pk ON c.r_constraint_name = pk.constraint_name
            AND fk.position = pk.position
        WHERE fk.constraint_name = 'FK_TASKSTEP_SCHEDSTEP'
        ORDER BY fk.position
    """)

    mappings = cursor.fetchall()
    print("   SCHED_STEP -> TASK_STEP:")
    for mapping in mappings:
        print(f"   {mapping[1]}. {mapping[0]} -> {mapping[2]}")

    # 5. Verificar si existe el registro problemático
    print()
    print("5. VERIFICACIÓN DEL REGISTRO PROBLEMÁTICO:")
    print("-" * 80)
    print("   Buscando en TASK_STEP: (4030000, 126632, 215883)")

    cursor.execute("""
        SELECT TASK_DB_ID, TASK_ID, STEP_ID, STEP_ORD, SUBSTR(STEP_LDESC, 1, 50)
        FROM TASK_STEP
        WHERE TASK_DB_ID = 4030000
        AND TASK_ID = 126632
        AND STEP_ID = 215883
    """)

    row = cursor.fetchone()
    if row:
        print(f"   [OK] ENCONTRADO:")
        print(f"       TASK_DB_ID={row[0]}, TASK_ID={row[1]}, STEP_ID={row[2]}")
        print(f"       STEP_ORD={row[3]}")
        print(f"       STEP_LDESC={row[4]}...")
    else:
        print(f"   [X] NO ENCONTRADO en la base de datos")

    # 6. Diagnóstico
    print()
    print("6. DIAGNÓSTICO:")
    print("-" * 80)

    if len(mappings) == 3:
        fk_map = {m[0]: m[2] for m in mappings}

        if 'TASK_STEP_ID' in fk_map:
            if fk_map['TASK_STEP_ID'] == 'STEP_ID':
                print("   [OK] El mapeo es CORRECTO:")
                print("       SCHED_STEP.TASK_STEP_ID -> TASK_STEP.STEP_ID")

                if not row:
                    print()
                    print("   [!] PROBLEMA: El registro NO existe en TASK_STEP")
                    print("       - Verificar que TASK_STEP se haya cargado completamente")
                    print("       - Verificar logs de carga de TASK_STEP")
                else:
                    print()
                    print("   [?] EXTRAÑO: El mapeo es correcto Y el registro existe")
                    print("       - Posible problema de índice corrupto")
                    print("       - Probar: ALTER INDEX PK_TASK_STEP REBUILD;")

            else:
                print(f"   [X] MAPEO INCORRECTO:")
                print(f"       SCHED_STEP.TASK_STEP_ID -> TASK_STEP.{fk_map['TASK_STEP_ID']}")
                print(f"       Debería ser: TASK_STEP.STEP_ID")
                print()
                print("   SOLUCIÓN: Recrear la FK")
        else:
            print("   [!] La FK no incluye TASK_STEP_ID")

    # 7. Solución propuesta
    print()
    print("7. SOLUCIÓN PROPUESTA:")
    print("-" * 80)

    if len(mappings) > 0:
        fk_map = {m[0]: m[2] for m in mappings}
        if 'TASK_STEP_ID' in fk_map and fk_map['TASK_STEP_ID'] != 'STEP_ID':
            print()
            print("   -- Eliminar la FK incorrecta")
            print("   ALTER TABLE SCHED_STEP DROP CONSTRAINT FK_TASKSTEP_SCHEDSTEP;")
            print()
            print("   -- Recrear la FK con el mapeo correcto")
            print("   ALTER TABLE SCHED_STEP ADD CONSTRAINT FK_TASKSTEP_SCHEDSTEP")
            print("   FOREIGN KEY (TASK_DB_ID, TASK_ID, TASK_STEP_ID)")
            print("   REFERENCES TASK_STEP(TASK_DB_ID, TASK_ID, STEP_ID);")
            print()
            print("   -- Recargar los registros con error")
            print("   -- Usar: sqlldr con el archivo errors/SCHED_STEP.csv")
        else:
            print("   La FK parece estar correctamente definida.")
            print("   El problema puede ser:")
            print("   - Índice corrupto en TASK_STEP")
            print("   - Estadísticas desactualizadas")
            print("   - TASK_STEP no cargado completamente")

    cursor.close()
    connection.close()

except oracledb.Error as e:
    error_obj, = e.args
    print(f"Error de Oracle: {error_obj.message}")
    print()
    print("La base de datos no está disponible.")
    print("Por favor, asegúrate de que Oracle esté ejecutándose e intenta nuevamente.")
except Exception as e:
    print(f"Error: {e}")
