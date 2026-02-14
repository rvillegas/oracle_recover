import oracledb
import os

# Configuración
username = os.getenv('ORACLE_USER', 'system')
password = os.getenv('ORACLE_PASSWORD', 'sara1daniel')
dsn = os.getenv('ORACLE_DSN', 'localhost:1521/MXI_VIVA')

print("=" * 80)
print("PRUEBA DE INSERT EN SCHED_PANEL")
print("=" * 80)
print()

try:
    connection = oracledb.connect(user=username, password=password, dsn=dsn)
    cursor = connection.cursor()

    # Datos de prueba (del CSV)
    test_data = {
        'SCHED_DB_ID': '4030000',
        'SCHED_ID': '999999999',  # Usar ID que no existe
        'SCHED_PANEL_ID': '999999999',
        'PANEL_DB_ID': '4030000',
        'PANEL_ID': '100018',
        'OPN_MPC_SCHED_DB_ID': '',  # VACÍO
        'OPN_MPC_SCHED_ID': '',
        'OPN_MPC_SCHED_PANEL_ID': '',
        'CLS_MPC_SCHED_DB_ID': '',
        'CLS_MPC_SCHED_ID': '',
        'CLS_MPC_SCHED_PANEL_ID': '',
        'RSTAT_CD': '0',
        'CREATION_DT': '2022-10-26 17:44:03',
        'REVISION_DT': '2022-10-26 17:44:03',
        'REVISION_DB_ID': '4030000',
        'REVISION_USER': 'MXA_PROD'
    }

    print("1. PRUEBA 1: Insertar con cadenas vacías ''")
    print("-" * 80)

    sql1 = """
        INSERT INTO SCHED_PANEL (
            SCHED_DB_ID, SCHED_ID, SCHED_PANEL_ID, PANEL_DB_ID, PANEL_ID,
            OPN_MPC_SCHED_DB_ID, OPN_MPC_SCHED_ID, OPN_MPC_SCHED_PANEL_ID,
            CLS_MPC_SCHED_DB_ID, CLS_MPC_SCHED_ID, CLS_MPC_SCHED_PANEL_ID,
            RSTAT_CD, CREATION_DT, REVISION_DT, REVISION_DB_ID, REVISION_USER
        ) VALUES (
            :1, :2, :3, :4, :5,
            :6, :7, :8,
            :9, :10, :11,
            :12, TO_DATE(:13, 'YYYY-MM-DD HH24:MI:SS'), TO_DATE(:14, 'YYYY-MM-DD HH24:MI:SS'), :15, :16
        )
    """

    values1 = [
        test_data['SCHED_DB_ID'],
        test_data['SCHED_ID'],
        test_data['SCHED_PANEL_ID'],
        test_data['PANEL_DB_ID'],
        test_data['PANEL_ID'],
        test_data['OPN_MPC_SCHED_DB_ID'],  # '' vacío
        test_data['OPN_MPC_SCHED_ID'],
        test_data['OPN_MPC_SCHED_PANEL_ID'],
        test_data['CLS_MPC_SCHED_DB_ID'],
        test_data['CLS_MPC_SCHED_ID'],
        test_data['CLS_MPC_SCHED_PANEL_ID'],
        test_data['RSTAT_CD'],
        test_data['CREATION_DT'],
        test_data['REVISION_DT'],
        test_data['REVISION_DB_ID'],
        test_data['REVISION_USER']
    ]

    try:
        cursor.execute(sql1, values1)
        print("   [OK] INSERT exitoso con cadenas vacías")
        connection.rollback()
    except oracledb.DatabaseError as e:
        error_obj, = e.args
        print(f"   [ERROR] {error_obj.message}")
        connection.rollback()

    print()
    print("2. PRUEBA 2: Insertar con None (NULL)")
    print("-" * 80)

    values2 = [
        test_data['SCHED_DB_ID'],
        test_data['SCHED_ID'],
        test_data['SCHED_PANEL_ID'],
        test_data['PANEL_DB_ID'],
        test_data['PANEL_ID'],
        None if test_data['OPN_MPC_SCHED_DB_ID'] == '' else test_data['OPN_MPC_SCHED_DB_ID'],
        None if test_data['OPN_MPC_SCHED_ID'] == '' else test_data['OPN_MPC_SCHED_ID'],
        None if test_data['OPN_MPC_SCHED_PANEL_ID'] == '' else test_data['OPN_MPC_SCHED_PANEL_ID'],
        None if test_data['CLS_MPC_SCHED_DB_ID'] == '' else test_data['CLS_MPC_SCHED_DB_ID'],
        None if test_data['CLS_MPC_SCHED_ID'] == '' else test_data['CLS_MPC_SCHED_ID'],
        None if test_data['CLS_MPC_SCHED_PANEL_ID'] == '' else test_data['CLS_MPC_SCHED_PANEL_ID'],
        test_data['RSTAT_CD'],
        test_data['CREATION_DT'],
        test_data['REVISION_DT'],
        test_data['REVISION_DB_ID'],
        test_data['REVISION_USER']
    ]

    try:
        cursor.execute(sql1, values2)
        print("   [OK] INSERT exitoso con None")
        print("   Limpiando registro de prueba...")
        cursor.execute(f"DELETE FROM SCHED_PANEL WHERE SCHED_ID = {test_data['SCHED_ID']}")
        connection.commit()
        print("   [OK] Registro de prueba eliminado")
    except oracledb.DatabaseError as e:
        error_obj, = e.args
        print(f"   [ERROR] {error_obj.message}")
        connection.rollback()

    print()
    print("3. DIAGNÓSTICO:")
    print("-" * 80)
    print("   Si PRUEBA 1 falla y PRUEBA 2 funciona:")
    print("   → El problema es que cadenas vacías '' no se convierten a NULL")
    print("   → Oracle NUMBER no acepta '' como NULL implícito")
    print()
    print("   SOLUCIÓN:")
    print("   → El script load_missing_and_track_errors.py ya convierte '' a None")
    print("   → Pero puede haber un bug en la conversión")
    print("   → Verificar que val.strip() == '' se convierta correctamente a None")

    cursor.close()
    connection.close()

except oracledb.Error as e:
    error_obj, = e.args
    print(f"Error de Oracle: {error_obj.message}")
except Exception as e:
    print(f"Error: {e}")
