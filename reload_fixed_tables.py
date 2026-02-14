#!/usr/bin/env python3
"""
Reload tables with fixed decimal precision
"""

import subprocess
import os
import glob
import re

# Tables that were fixed
TABLES_TO_RELOAD = [
    ('INV_LOC_BIN', 19745),
    ('FL_LEG', 14091),
    ('FNC_XACTION_LOG', 16531),
    ('EVT_TOOL', 92378),
    ('INV_LOC_STOCK', 3003),
]

print("=" * 120)
print("RELOAD TABLES WITH FIXED DECIMAL PRECISION")
print("=" * 120)
print()

# Step 1: Disable FKs and delete existing data
print("Step 1: Disabling FKs and clearing tables...")
print()

for table_name, expected_rows in TABLES_TO_RELOAD:
    print(f"Processing: {table_name}")

    # Disable FKs
    sql_disable = f"""
    DECLARE
    BEGIN
        FOR fk IN (
            SELECT constraint_name
            FROM user_constraints
            WHERE table_name = '{table_name}'
            AND constraint_type = 'R'
        ) LOOP
            EXECUTE IMMEDIATE 'ALTER TABLE {table_name} DISABLE CONSTRAINT ' || fk.constraint_name;
        END LOOP;
    END;
    /
    """

    # Delete data
    sql_delete = f"DELETE FROM {table_name}; COMMIT;"

    # Execute
    cmd = ['sqlplus', '-S', 'system/sara1daniel@localhost:1521/MXI_VIVA']
    result = subprocess.run(cmd, input=sql_disable + '\n' + sql_delete + '\nEXIT;',
                          capture_output=True, text=True)

    if result.returncode == 0:
        print(f"  [OK] FKs disabled and data cleared")
    else:
        print(f"  [ERROR] {result.stderr}")

    print()

# Step 2: Reload data
print("=" * 120)
print("Step 2: Reloading data with fixed CSVs...")
print("=" * 120)
print()

total_loaded = 0
total_rejected = 0

for table_name, expected_rows in TABLES_TO_RELOAD:
    print(f"[{TABLES_TO_RELOAD.index((table_name, expected_rows))+1}/{len(TABLES_TO_RELOAD)}] {table_name}")

    # Find CSV files
    csv_files = []
    csv_pattern1 = f'mxi_data/{table_name}.csv'
    if os.path.exists(csv_pattern1):
        csv_files.append(csv_pattern1)

    csv_pattern2 = f'mxi_data/{table_name}_*.csv'
    csv_files.extend(glob.glob(csv_pattern2))

    if not csv_files:
        print(f"  [ERROR] No CSV found")
        print()
        continue

    table_loaded = 0
    table_rejected = 0

    for csv_idx, csv_file in enumerate(sorted(csv_files), 1):
        log_file = f'data_load_logs/{table_name}_FIXED_{csv_idx}.log'
        bad_file = f'data_load_logs/{table_name}_FIXED_{csv_idx}.bad'

        cmd = [
            'sqlldr',
            'system/sara1daniel@localhost:1521/MXI_VIVA',
            f'control=data_load_scripts/{table_name}.ctl',
            f'data={os.path.abspath(csv_file)}',
            f'log={log_file}',
            f'bad={bad_file}',
            'errors=999999',
            'skip=1'
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

            if result.returncode <= 2:
                if os.path.exists(log_file):
                    with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                        log_content = f.read()

                    match = re.search(r'(\d+)\s+Rows successfully loaded', log_content)
                    rows_loaded = int(match.group(1)) if match else 0

                    match = re.search(r'(\d+)\s+Rows not loaded due to data errors', log_content)
                    rows_rejected = int(match.group(1)) if match else 0

                    table_loaded += rows_loaded
                    table_rejected += rows_rejected

                    if rows_loaded > 0:
                        print(f"  [+] Loaded: {rows_loaded:,}")
                    if rows_rejected > 0:
                        print(f"  [!] Rejected: {rows_rejected:,}")

                        # Show error
                        if 'ORA-' in log_content:
                            errors = re.findall(r'(ORA-\d+:[^\n]+)', log_content)
                            if errors:
                                print(f"      Error: {errors[0][:80]}")
            else:
                print(f"  [X] ERROR (code {result.returncode})")

        except subprocess.TimeoutExpired:
            print(f"  [X] TIMEOUT")
        except Exception as e:
            print(f"  [X] EXCEPTION: {e}")

    total_loaded += table_loaded
    total_rejected += table_rejected

    success_rate = 100 * table_loaded / expected_rows if expected_rows > 0 else 0

    if table_rejected == 0:
        print(f"  [OK] {table_name}: {table_loaded:,} loaded ({success_rate:.1f}%)")
    else:
        print(f"  [!!] {table_name}: {table_loaded:,} loaded, {table_rejected:,} rejected ({success_rate:.1f}%)")

    print()

# Step 3: Re-enable FKs
print("=" * 120)
print("Step 3: Re-enabling FKs...")
print("=" * 120)
print()

for table_name, _ in TABLES_TO_RELOAD:
    sql_enable = f"""
    DECLARE
    BEGIN
        FOR fk IN (
            SELECT constraint_name
            FROM user_constraints
            WHERE table_name = '{table_name}'
            AND constraint_type = 'R'
        ) LOOP
            EXECUTE IMMEDIATE 'ALTER TABLE {table_name} ENABLE NOVALIDATE CONSTRAINT ' || fk.constraint_name;
        END LOOP;
    END;
    /
    """

    cmd = ['sqlplus', '-S', 'system/sara1daniel@localhost:1521/MXI_VIVA']
    result = subprocess.run(cmd, input=sql_enable + '\nEXIT;',
                          capture_output=True, text=True)

    if result.returncode == 0:
        print(f"  [OK] {table_name} FKs re-enabled")
    else:
        print(f"  [ERROR] {table_name}: {result.stderr}")

print()
print("=" * 120)
print("SUMMARY")
print("=" * 120)
print(f"Total loaded:   {total_loaded:,}")
print(f"Total rejected: {total_rejected:,}")
print()

if total_rejected == 0:
    print("[OK] All tables reloaded successfully with fixed precision!")
else:
    print(f"[!!] Some records rejected - check logs in data_load_logs/*_FIXED_*.log")
