import oracledb
import sys
import time

USER = "system"
PASSWORD = "sara1daniel"
DSN = "localhost:1521/MXI_VIVA"

print(f"Attempting to connect to {DSN} as {USER}...")
start = time.time()
try:
    # Attempt connection with a timeout (if supported by the driver/client)
    # Note: tcp_connect_timeout is available in python-oracledb thin mode
    conn = oracledb.connect(
        user=USER, 
        password=PASSWORD, 
        dsn=DSN,
        tcp_connect_timeout=10
    )
    print("Connection successful!")
    conn.close()
except Exception as e:
    print(f"Connection failed after {time.time() - start:.2f} seconds")
    print(f"Error: {e}")
