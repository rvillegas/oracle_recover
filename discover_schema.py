import oracledb
import json
import os
import sys
import time

# Configuration
USER = "system"
PASSWORD = "sara1daniel"
DSN = "localhost:1521/MXI_VIVA"

def get_connection():
    print(f"Connecting to {DSN} as {USER}...")
    return oracledb.connect(
        user=USER, 
        password=PASSWORD, 
        dsn=DSN,
        tcp_connect_timeout=20 # 20 seconds timeout
    )

def log(msg):
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {msg}"
    print(line)
    with open("progress.log", "a") as f:
        f.write(line + "\n")

def discover_schema():
    log("Starting schema discovery...")
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        log("Connected. Identifying schema owners...")
        
        # Find owner with most tables (excluding system schemas, but allowing SYSTEM as requested)
        cursor.execute("""
            SELECT OWNER, COUNT(*) 
            FROM ALL_TABLES 
            WHERE OWNER NOT IN ('SYS', 'OUTLN', 'DBSNMP', 'WMSYS', 'APPQOSSYS', 'CTXSYS', 'XDB')
            GROUP BY OWNER 
            ORDER BY 2 DESC
        """)
        owners = cursor.fetchall()
        
        if not owners:
            log("No user schemas found.")
            return

        # Prefer SYSTEM if available and has tables, otherwise take the one with most tables
        target_owner = owners[0][0]
        for owner, count in owners:
            if owner == 'SYSTEM':
                target_owner = owner
                break
        
        log(f"Target Schema identified: {target_owner} ({[o[1] for o in owners if o[0] == target_owner][0]} tables)")
        
        schema_data = {
            "owner": target_owner,
            "tables": {}
        }

        # Get Tables
        log(f"Fetching table details for {target_owner}...")
        cursor.execute(f"""
            SELECT TABLE_NAME, NUM_ROWS 
            FROM ALL_TABLES 
            WHERE OWNER = :owner
            ORDER BY TABLE_NAME
        """, owner=target_owner)
        
        tables = cursor.fetchall()
        log(f"Found {len(tables)} tables.")
        
        for table_name, num_rows in tables:
            schema_data["tables"][table_name] = {
                "num_rows": num_rows,
                "columns": [],
                "indexes": [],
                "constraints": []
            }

        # Get Columns
        log("Fetching columns...")
        cursor.execute(f"""
            SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE, DATA_LENGTH, NULLABLE
            FROM ALL_TAB_COLUMNS
            WHERE OWNER = :owner
            ORDER BY TABLE_NAME, COLUMN_ID
        """, owner=target_owner)
        
        row_count = 0
        for row in cursor:
            row_count += 1
            t_name, c_name, d_type, d_len, nullable = row
            if t_name in schema_data["tables"]:
                schema_data["tables"][t_name]["columns"].append({
                    "name": c_name,
                    "type": d_type,
                    "length": d_len,
                    "nullable": nullable
                })
        log(f"Processed {row_count} columns.")

        # Get Indexes (Optimized)
        log("Fetching indexes...")
        # First get all index definitions
        cursor.execute(f"""
            SELECT TABLE_NAME, INDEX_NAME, UNIQUENESS
            FROM ALL_INDEXES
            WHERE OWNER = :owner
        """, owner=target_owner)
        
        indexes = cursor.fetchall()
        log(f"Found {len(indexes)} indexes. Fetching index columns...")

        # Pre-fetch all index columns to avoid N+1 queries
        cursor.execute(f"""
            SELECT INDEX_NAME, COLUMN_NAME 
            FROM ALL_IND_COLUMNS 
            WHERE INDEX_OWNER = :owner
            ORDER BY INDEX_NAME, COLUMN_POSITION
        """, owner=target_owner)
        
        index_columns_map = {}
        for row in cursor:
            idx_name, col_name = row
            if idx_name not in index_columns_map:
                index_columns_map[idx_name] = []
            index_columns_map[idx_name].append(col_name)

        # Assemble indexes
        for row in indexes:
            t_name, i_name, unique = row
            if t_name in schema_data["tables"]:
                cols = index_columns_map.get(i_name, [])
                schema_data["tables"][t_name]["indexes"].append({
                    "name": i_name,
                    "unique": unique,
                    "columns": cols
                })
        log("Index processing complete.")

        # Get Constraints (PK, FK)
        log("Fetching constraints...")
        cursor.execute(f"""
            SELECT TABLE_NAME, CONSTRAINT_NAME, CONSTRAINT_TYPE, R_CONSTRAINT_NAME
            FROM ALL_CONSTRAINTS
            WHERE OWNER = :owner AND CONSTRAINT_TYPE IN ('P', 'R')
        """, owner=target_owner)
        
        constraints = cursor.fetchall()
        log(f"Found {len(constraints)} constraints.")
        
        for row in constraints:
            t_name, c_name, c_type, r_name = row
            if t_name in schema_data["tables"]:
                schema_data["tables"][t_name]["constraints"].append({
                    "name": c_name,
                    "type": c_type, # P = Primary Key, R = Foreign Key
                    "related_constraint": r_name
                })

        conn.close()
        
        # Save to file
        output_file = 'schema_dump.json'
        with open(output_file, 'w') as f:
            json.dump(schema_data, f, indent=2)
            
        log(f"Schema discovery complete. Data saved to {output_file}")

    except Exception as e:
        log(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    discover_schema()
