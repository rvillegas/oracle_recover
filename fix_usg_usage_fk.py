import oracledb
import os

# Configuración de la conexión
username = os.getenv('ORACLE_USER', 'system')
password = os.getenv('ORACLE_PASSWORD', 'sara1daniel')
dsn = os.getenv('ORACLE_DSN', 'localhost:1521/MXI_VIVA')

print("=" * 80)
print("VERIFICACIÓN Y CORRECCIÓN DE FK_USGUSREC_USGUSDATA")
print("=" * 80)
print()

try:
    connection = oracledb.connect(user=username, password=password, dsn=dsn)
    cursor = connection.cursor()

    # 1. Verificar cuántos registros hay
    print("1. CONTEO DE REGISTROS:")
    print("-" * 80)

    cursor.execute("SELECT COUNT(*) FROM USG_USAGE_DATA")
    usg_data_count = cursor.fetchone()[0]
    print(f"   USG_USAGE_DATA: {usg_data_count:,} registros")

    cursor.execute("SELECT COUNT(*) FROM USG_USAGE_RECORD")
    usg_record_count = cursor.fetchone()[0]
    print(f"   USG_USAGE_RECORD: {usg_record_count:,} registros")

    cursor.execute("SELECT COUNT(*) FROM USG_USAGE_DATA WHERE USAGE_RECORD_ID IS NULL")
    null_count = cursor.fetchone()[0]
    print(f"   USG_USAGE_DATA con USAGE_RECORD_ID NULL: {null_count:,}")

    # 2. Verificar el estado de la FK
    print()
    print("2. ESTADO DE LA FK_USGUSREC_USGUSDATA:")
    print("-" * 80)

    cursor.execute("""
        SELECT constraint_name, constraint_type, status, validated, deferrable, deferred
        FROM user_constraints
        WHERE constraint_name = 'FK_USGUSREC_USGUSDATA'
    """)

    fk_info = cursor.fetchone()
    if fk_info:
        print(f"   Constraint: {fk_info[0]}")
        print(f"   Tipo: {fk_info[1]}")
        print(f"   Estado: {fk_info[2]} (ENABLED o DISABLED)")
        print(f"   Validado: {fk_info[3]} (VALIDATED o NOT VALIDATED)")
        print(f"   Deferrable: {fk_info[4]}")
        print(f"   Deferred: {fk_info[5]}")

        if fk_info[2] == 'DISABLED':
            print()
            print("   [!] LA FK ESTÁ DESHABILITADA")
            print("       Los datos se cargaron sin validar la integridad referencial")
    else:
        print("   [!] FK_USGUSREC_USGUSDATA no existe")

    # 3. Ver el mapeo de la FK
    print()
    print("3. MAPEO DE LA FK:")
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
        WHERE fk.constraint_name = 'FK_USGUSREC_USGUSDATA'
        ORDER BY fk.position
    """)

    mappings = cursor.fetchall()
    if mappings:
        print("   USG_USAGE_DATA -> USG_USAGE_RECORD:")
        for mapping in mappings:
            print(f"   {mapping[1]}. {mapping[0]} -> {mapping[2]}")
    else:
        print("   No se pudo obtener el mapeo")

    # 4. Verificar registros que violan la FK
    print()
    print("4. VERIFICACIÓN DE INTEGRIDAD REFERENCIAL:")
    print("-" * 80)

    cursor.execute("""
        SELECT COUNT(*) FROM USG_USAGE_DATA ud
        WHERE ud.USAGE_RECORD_ID IS NOT NULL
        AND NOT EXISTS (
            SELECT 1 FROM USG_USAGE_RECORD ur
            WHERE ur.USAGE_RECORD_ID = ud.USAGE_RECORD_ID
        )
    """)

    violations = cursor.fetchone()[0]
    print(f"   Registros que violan la FK: {violations:,}")

    if violations > 0:
        print()
        print("   [!] HAY VIOLACIONES DE LA FK")
        print("   Estos registros referencian a USG_USAGE_RECORD que no existen")

        # Mostrar algunos ejemplos
        cursor.execute("""
            SELECT ud.USAGE_DATA_ID, ud.USAGE_RECORD_ID
            FROM USG_USAGE_DATA ud
            WHERE ud.USAGE_RECORD_ID IS NOT NULL
            AND NOT EXISTS (
                SELECT 1 FROM USG_USAGE_RECORD ur
                WHERE ur.USAGE_RECORD_ID = ud.USAGE_RECORD_ID
            )
            AND ROWNUM <= 5
        """)

        examples = cursor.fetchall()
        print()
        print("   Ejemplos de violaciones:")
        for ex in examples:
            print(f"   - USAGE_DATA_ID: {ex[0]}")
            print(f"     USAGE_RECORD_ID faltante: {ex[1]}")

    # 5. Verificar si USG_USAGE_RECORD tiene todos los padres
    print()
    print("5. VERIFICACIÓN DE USG_USAGE_RECORD:")
    print("-" * 80)

    cursor.execute("""
        SELECT COUNT(DISTINCT USAGE_RECORD_ID)
        FROM USG_USAGE_DATA
        WHERE USAGE_RECORD_ID IS NOT NULL
    """)

    distinct_refs = cursor.fetchone()[0]
    print(f"   USAGE_RECORD_IDs únicos referenciados: {distinct_refs:,}")
    print(f"   USAGE_RECORD_IDs en la tabla padre: {usg_record_count:,}")

    if distinct_refs > usg_record_count:
        print()
        print(f"   [!] PROBLEMA: Se referencian {distinct_refs - usg_record_count:,} más registros")
        print("       de los que existen en USG_USAGE_RECORD")

    # 6. Diagnóstico
    print()
    print("6. DIAGNÓSTICO:")
    print("-" * 80)

    if fk_info and fk_info[2] == 'DISABLED':
        print("   [!] La FK está DESHABILITADA")
        print()
        print("   EXPLICACIÓN:")
        print("   - Los datos se cargaron sin validar la FK")
        print("   - Por eso SQL*Loader reportó errores, pero los datos se insertaron")
        print("   - Los errores en el archivo son 'simulados' por SQL*Loader")
        print()
        print("   SOLUCIÓN:")
        print("   1. Verificar que USG_USAGE_RECORD esté completo")
        print("   2. Si hay violaciones, corregirlas primero")
        print("   3. Habilitar y validar la FK:")
        print()
        print("      ALTER TABLE USG_USAGE_DATA")
        print("      ENABLE VALIDATE CONSTRAINT FK_USGUSREC_USGUSDATA;")

    elif violations > 0:
        print("   [!] Hay violaciones de integridad referencial")
        print()
        print("   OPCIONES:")
        print("   1. Cargar los registros faltantes en USG_USAGE_RECORD")
        print("   2. Eliminar o corregir los registros huérfanos en USG_USAGE_DATA")
        print()
        print("   -- Para ver los USAGE_RECORD_ID faltantes:")
        print("   SELECT DISTINCT ud.USAGE_RECORD_ID")
        print("   FROM USG_USAGE_DATA ud")
        print("   WHERE ud.USAGE_RECORD_ID IS NOT NULL")
        print("   AND NOT EXISTS (")
        print("       SELECT 1 FROM USG_USAGE_RECORD ur")
        print("       WHERE ur.USAGE_RECORD_ID = ud.USAGE_RECORD_ID")
        print("   );")

    else:
        print("   [OK] No hay violaciones de integridad referencial")
        print("   Todos los registros son válidos")

    cursor.close()
    connection.close()

except oracledb.Error as e:
    error_obj, = e.args
    print(f"Error de Oracle: {error_obj.message}")
    print()
    print("Asegúrate de que Oracle esté ejecutándose.")
except Exception as e:
    print(f"Error: {e}")
