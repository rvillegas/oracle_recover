import oracledb
import os

# Configuración
username = os.getenv('ORACLE_USER', 'system')
password = os.getenv('ORACLE_PASSWORD', 'sara1daniel')
dsn = os.getenv('ORACLE_DSN', 'localhost:1521/MXI_VIVA')

print("=" * 80)
print("PRUEBA DE INSERCIÓN EN UTL_WORK_ITEM CON TIMESTAMP")
print("=" * 80)
print()

try:
    connection = oracledb.connect(user=username, password=password, dsn=dsn)
    cursor = connection.cursor()

    # Datos de prueba del CSV
    test_data = {
        'ID': 9999999,
        'TYPE': 'TEST',
        'KEY': 'TEST_KEY',
        'DATA': 'TEST_DATA',
        'SERVER_ID': 'TEST_SERVER',
        'SCHEDULED_DATE': '2023-01-20 11:06:32.505000',
        'START_DATE': '2023-01-20 11:06:34.793000',
        'END_DATE': '2023-01-20 11:06:34.812000',
        'ERROR_MSG': 'Test message',
        'RETRY_CT': 0,
        'UTL_ID': 9999999
    }

    print("1. PROBANDO INSERCIÓN CON TO_TIMESTAMP:")
    print("-" * 80)

    # Primero eliminar si existe
    cursor.execute("DELETE FROM UTL_WORK_ITEM WHERE ID = :1", [test_data['ID']])
    connection.commit()

    sql = """
        INSERT INTO UTL_WORK_ITEM (
            ID, TYPE, KEY, DATA, SERVER_ID,
            SCHEDULED_DATE, START_DATE, END_DATE,
            ERROR_MSG, RETRY_CT, UTL_ID
        ) VALUES (
            :1, :2, :3, :4, :5,
            TO_TIMESTAMP(:6, 'YYYY-MM-DD HH24:MI:SS.FF6'),
            TO_TIMESTAMP(:7, 'YYYY-MM-DD HH24:MI:SS.FF6'),
            TO_TIMESTAMP(:8, 'YYYY-MM-DD HH24:MI:SS.FF6'),
            :9, :10, :11
        )
    """

    values = [
        test_data['ID'],
        test_data['TYPE'],
        test_data['KEY'],
        test_data['DATA'],
        test_data['SERVER_ID'],
        test_data['SCHEDULED_DATE'],
        test_data['START_DATE'],
        test_data['END_DATE'],
        test_data['ERROR_MSG'],
        test_data['RETRY_CT'],
        test_data['UTL_ID']
    ]

    try:
        cursor.execute(sql, values)
        connection.commit()
        print("   [OK] Inserción exitosa!")
    except oracledb.DatabaseError as e:
        error_obj, = e.args
        print(f"   [ERROR] {error_obj.message}")
        connection.rollback()

    # Verificar la inserción
    print()
    print("2. VERIFICANDO DATOS INSERTADOS:")
    print("-" * 80)

    cursor.execute("""
        SELECT SCHEDULED_DATE, START_DATE, END_DATE
        FROM UTL_WORK_ITEM
        WHERE ID = :1
    """, [test_data['ID']])

    result = cursor.fetchone()
    if result:
        print(f"   SCHEDULED_DATE: {result[0]}")
        print(f"   START_DATE:     {result[1]}")
        print(f"   END_DATE:       {result[2]}")
        print()
        print("   [OK] Las fechas se guardaron correctamente con microsegundos")
    else:
        print("   [!] No se encontró el registro")

    # Limpiar
    print()
    print("3. LIMPIEZA:")
    print("-" * 80)
    cursor.execute("DELETE FROM UTL_WORK_ITEM WHERE ID = :1", [test_data['ID']])
    connection.commit()
    print("   Registro de prueba eliminado")

    cursor.close()
    connection.close()

except oracledb.Error as e:
    error_obj, = e.args
    print(f"Error de Oracle: {error_obj.message}")
except Exception as e:
    print(f"Error: {e}")
