import oracledb
import json
import os
import sys

# Configuration
USER = "system"
PASSWORD = "sara1daniel"
DSN = "localhost:1521/MXI_VIVA"

def discover_lite():
    print(f"Connecting to {DSN} as {USER}...")
    try:
        conn = oracledb.connect(user=USER, password=PASSWORD, dsn=DSN)
        cursor = conn.cursor()
        
        print("Connected. Fetching schema owners...")
        
        # Find owner with most tables (excluding system schemas)
        cursor.execute("""
            SELECT OWNER, COUNT(*) 
            FROM ALL_TABLES 
            WHERE OWNER NOT IN ('SYS', 'SYSTEM', 'OUTLN', 'DBSNMP', 'WMSYS', 'APPQOSSYS', 'CTXSYS', 'XDB')
            GROUP BY OWNER 
            ORDER BY 2 DESC
        """)
        owners = cursor.fetchall()
        
        print("\nSchemas found:")
        for owner, count in owners:
            print(f"  {owner}: {count} tables")
            
        conn.close()

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    discover_lite()
