import oracledb
import os

# Configuración de la conexión
username = os.getenv('ORACLE_USER', 'system')
password = os.getenv('ORACLE_PASSWORD', 'sara1daniel')
dsn = os.getenv('ORACLE_DSN', 'localhost:1521/MXI_VIVA')

print("=" * 80)
print("CORRECCIÓN: Permitir NULL en SCHED_PANEL.OPN_MPC_SCHED_DB_ID")
print("=" * 80)
print()

try:
    connection = oracledb.connect(user=username, password=password, dsn=dsn)
    cursor = connection.cursor()

    # 1. Verificar estado actual
    print("1. ESTADO ACTUAL DE LA COLUMNA:")
    print("-" * 80)

    cursor.execute("""
        SELECT column_name, data_type, nullable, data_default
        FROM user_tab_columns
        WHERE table_name = 'SCHED_PANEL'
        AND column_name = 'OPN_MPC_SCHED_DB_ID'
    """)

    col_info = cursor.fetchone()
    if col_info:
        print(f"   Columna: {col_info[0]}")
        print(f"   Tipo: {col_info[1]}")
        print(f"   Nullable: {col_info[2]} (Y=Permite NULL, N=No permite NULL)")
        print(f"   Default: {col_info[3] if col_info[3] else 'Sin valor default'}")
    else:
        print("   [!] No se encontró la columna OPN_MPC_SCHED_DB_ID")
        cursor.close()
        connection.close()
        exit(1)

    # 2. Verificar si hay datos en la tabla
    print()
    print("2. REGISTROS ACTUALES EN SCHED_PANEL:")
    print("-" * 80)

    cursor.execute("SELECT COUNT(*) FROM SCHED_PANEL")
    total = cursor.fetchone()[0]
    print(f"   Total de registros: {total:,}")

    cursor.execute("SELECT COUNT(*) FROM SCHED_PANEL WHERE OPN_MPC_SCHED_DB_ID IS NULL")
    nulls = cursor.fetchone()[0]
    print(f"   Registros con OPN_MPC_SCHED_DB_ID NULL: {nulls:,}")

    # 3. Modificar la columna
    print()
    print("3. MODIFICANDO LA COLUMNA:")
    print("-" * 80)

    if col_info[2] == 'N':
        print("   La columna NO permite NULL actualmente")
        print("   Ejecutando: ALTER TABLE SCHED_PANEL MODIFY (OPN_MPC_SCHED_DB_ID NULL)")

        try:
            cursor.execute("ALTER TABLE SCHED_PANEL MODIFY (OPN_MPC_SCHED_DB_ID NULL)")
            print("   [OK] Columna modificada exitosamente")
            connection.commit()
        except oracledb.DatabaseError as e:
            error_obj, = e.args
            print(f"   [ERROR] No se pudo modificar: {error_obj.message}")
            cursor.close()
            connection.close()
            exit(1)
    else:
        print("   [OK] La columna YA permite NULL, no es necesario modificar")

    # 4. Verificar el cambio
    print()
    print("4. VERIFICACIÓN DEL CAMBIO:")
    print("-" * 80)

    cursor.execute("""
        SELECT column_name, data_type, nullable
        FROM user_tab_columns
        WHERE table_name = 'SCHED_PANEL'
        AND column_name = 'OPN_MPC_SCHED_DB_ID'
    """)

    col_info_after = cursor.fetchone()
    print(f"   Columna: {col_info_after[0]}")
    print(f"   Tipo: {col_info_after[1]}")
    print(f"   Nullable: {col_info_after[2]} (Y=Permite NULL, N=No permite NULL)")

    if col_info_after[2] == 'Y':
        print()
        print("   [OK] ÉXITO: La columna ahora permite valores NULL")
    else:
        print()
        print("   [!] ADVERTENCIA: La columna sigue sin permitir NULL")

    # 5. Verificar otras columnas que puedan tener el mismo problema
    print()
    print("5. VERIFICANDO OTRAS COLUMNAS CON RESTRICCIÓN NOT NULL:")
    print("-" * 80)

    cursor.execute("""
        SELECT column_name, data_type
        FROM user_tab_columns
        WHERE table_name = 'SCHED_PANEL'
        AND nullable = 'N'
        ORDER BY column_id
    """)

    not_null_cols = cursor.fetchall()
    if not_null_cols:
        print(f"   Se encontraron {len(not_null_cols)} columnas con NOT NULL:")
        for col in not_null_cols:
            print(f"   - {col[0]} ({col[1]})")
    else:
        print("   No hay columnas con restricción NOT NULL")

    # 6. Sugerencias
    print()
    print("6. SIGUIENTES PASOS:")
    print("-" * 80)
    print("   1. Reintentar la carga de SCHED_PANEL:")
    print("      python load_missing_and_track_errors.py SCHED_PANEL --from-errors")
    print()
    print("   2. Si hay otros errores de NULL, modificar esas columnas también")
    print()
    print("   3. Verificar el resumen de errores:")
    print("      python summarize_errors.py")

    cursor.close()
    connection.close()

except oracledb.Error as e:
    error_obj, = e.args
    print(f"Error de Oracle: {error_obj.message}")
    print()
    print("Asegúrate de que Oracle esté ejecutándose.")
except Exception as e:
    print(f"Error: {e}")
