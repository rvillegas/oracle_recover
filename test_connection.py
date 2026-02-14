import oracledb
import os

USER = "system"
PASSWORD = "sara1daniel"
DSN = "localhost:1521/MXI_VIVA"

try:
    with open('connection_test_result.txt', 'w') as f:
        connection = oracledb.connect(user=USER, password=PASSWORD, dsn=DSN)
        f.write("Connected successfully!\n")
        cursor = connection.cursor()
        cursor.execute("SELECT 1 FROM DUAL")
        f.write(f"Query result: {cursor.fetchone()[0]}\n")
        connection.close()
except Exception as e:
    with open('connection_test_result.txt', 'w') as f:
        f.write(f"Connection failed: {e}\n")
