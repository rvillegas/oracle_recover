import oracledb
import sys

print("Python version:", sys.version)
print("oracledb version:", oracledb.__version__)

USER = "system"
PASSWORD = "sara1daniel"
DSN = "localhost:1521/MXI_VIVA"

print(f"Attempting to connect to {DSN} as {USER}...")

try:
    conn = oracledb.connect(
        user=USER, 
        password=PASSWORD, 
        dsn=DSN,
        tcp_connect_timeout=10
    )
    print("Successfully connected!")
    print("Server version:", conn.version)
    conn.close()
    print("Connection closed.")
except Exception as e:
    print("Connection failed:")
    print(e)
