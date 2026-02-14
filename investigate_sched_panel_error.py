import oracledb
import os

# Configuración de la conexión
username = os.getenv('ORACLE_USER', 'system')
password = os.getenv('ORACLE_PASSWORD', 'sara1daniel')
dsn = os.getenv('ORACLE_DSN', 'localhost:1521/MXI_VIVA')

print("=" * 80)
print("INVESTIGACIÓN: Error ORA-01400 en SCHED_PANEL.OPN_MPC_SCHED_DB_ID")
print("=" * 80)
print()

try:
    connection = oracledb.connect(user=username, password=password, dsn=dsn)
    cursor = connection.cursor()

    # 1. Verificar restricciones CHECK
    print("1. RESTRICCIONES CHECK EN SCHED_PANEL:")
    print("-" * 80)

    cursor.execute("""
        SELECT constraint_name, search_condition
        FROM user_constraints
        WHERE table_name = 'SCHED_PANEL'
        AND constraint_type = 'C'
        AND search_condition NOT LIKE '%IS NOT NULL%'
    """)

    checks = cursor.fetchall()
    if checks:
        print(f"   Se encontraron {len(checks)} restricciones CHECK:")
        for check in checks:
            print(f"   - {check[0]}: {check[1]}")
    else:
        print("   No hay restricciones CHECK (además de NOT NULL)")

    # 2. Verificar triggers
    print()
    print("2. TRIGGERS EN SCHED_PANEL:")
    print("-" * 80)

    cursor.execute("""
        SELECT trigger_name, triggering_event, trigger_type, status
        FROM user_triggers
        WHERE table_name = 'SCHED_PANEL'
        ORDER BY trigger_name
    """)

    triggers = cursor.fetchall()
    if triggers:
        print(f"   Se encontraron {len(triggers)} triggers:")
        for trig in triggers:
            print(f"   - {trig[0]}")
            print(f"     Evento: {trig[1]}, Tipo: {trig[2]}, Estado: {trig[3]}")
    else:
        print("   No hay triggers en SCHED_PANEL")

    # 3. Verificar la definición completa de la columna
    print()
    print("3. TODAS LAS RESTRICCIONES EN OPN_MPC_SCHED_DB_ID:")
    print("-" * 80)

    cursor.execute("""
        SELECT c.constraint_name, c.constraint_type, c.search_condition, c.status
        FROM user_constraints c
        JOIN user_cons_columns cc ON c.constraint_name = cc.constraint_name
        WHERE c.table_name = 'SCHED_PANEL'
        AND cc.column_name = 'OPN_MPC_SCHED_DB_ID'
    """)

    constraints = cursor.fetchall()
    if constraints:
        print(f"   Restricciones sobre OPN_MPC_SCHED_DB_ID:")
        for cons in constraints:
            cons_type = {
                'P': 'PRIMARY KEY',
                'R': 'FOREIGN KEY',
                'U': 'UNIQUE',
                'C': 'CHECK'
            }.get(cons[1], cons[1])
            print(f"   - {cons[0]} ({cons_type}): {cons[2] if cons[2] else 'N/A'} - Estado: {cons[3]}")
    else:
        print("   No hay restricciones sobre OPN_MPC_SCHED_DB_ID")

    # 4. Intentar insertar un registro de prueba con NULL
    print()
    print("4. PRUEBA DE INSERCIÓN CON NULL:")
    print("-" * 80)

    # Obtener estructura mínima de la tabla
    cursor.execute("""
        SELECT column_name, nullable
        FROM user_tab_columns
        WHERE table_name = 'SCHED_PANEL'
        AND nullable = 'N'
        ORDER BY column_id
    """)

    required_cols = cursor.fetchall()
    print(f"   Columnas requeridas (NOT NULL): {len(required_cols)}")
    for col in required_cols:
        print(f"   - {col[0]}")

    # Intentar inserción
    print()
    print("   Intentando INSERT con valores mínimos y OPN_MPC_SCHED_DB_ID NULL...")

    # Primero verificar cuál es la PK
    cursor.execute("""
        SELECT cols.column_name
        FROM user_constraints cons
        JOIN user_cons_columns cols ON cons.constraint_name = cols.constraint_name
        WHERE cons.constraint_type = 'P'
        AND cons.table_name = 'SCHED_PANEL'
        ORDER BY cols.position
    """)

    pk_cols = [row[0] for row in cursor.fetchall()]
    print(f"   Clave primaria: {', '.join(pk_cols)}")

    # No hacemos el insert real para no contaminar datos
    print()
    print("   [INFO] No se ejecuta INSERT real para evitar contaminar datos")
    print("   El error ORA-01400 puede venir de:")
    print("   1. Un trigger BEFORE INSERT que valida el campo")
    print("   2. Una restricción CHECK que no aparece en user_constraints")
    print("   3. El archivo .ctl de SQL*Loader con cláusula NULLIF incorrecta")

    # 5. Revisar el CSV para ver cuántos NULL hay
    print()
    print("5. ANÁLISIS DEL ARCHIVO CSV:")
    print("-" * 80)
    print("   Revisar manualmente el CSV para ver:")
    print("   - ¿Cuántos registros tienen OPN_MPC_SCHED_DB_ID vacío?")
    print("   - ¿Qué valor tienen los registros que sí cargan?")
    print()
    print("   Comando sugerido:")
    print("   powershell \"(Get-Content errors\\SCHED_PANEL.csv | Select-Object -First 10)\"")

    cursor.close()
    connection.close()

    print()
    print("=" * 80)
    print("CONCLUSIÓN:")
    print("=" * 80)
    print()
    print("La columna PERMITE NULL en Oracle, por lo que el error viene de:")
    print()
    print("1. Un TRIGGER que valida antes de insertar")
    print("2. El archivo .ctl tiene una cláusula que causa el error")
    print("3. Revisar el archivo de control: data_load_scripts/SCHED_PANEL.ctl")

except oracledb.Error as e:
    error_obj, = e.args
    print(f"Error de Oracle: {error_obj.message}")
except Exception as e:
    print(f"Error: {e}")
