#!/usr/bin/env python3
"""
Reload EVT_LOC - largest table with 2.8M records
"""

import subprocess
import os
import glob
import re

print("=" * 120)
print("LOADING EVT_LOC - 2,869,149 records")
print("=" * 120)
print()

# Find CSV files for EVT_LOC
csv_dir = 'mxi_data'
csv_files = []

# Pattern 1: EVT_LOC.csv
csv_pattern1 = os.path.join(csv_dir, "EVT_LOC.csv")
if os.path.exists(csv_pattern1):
    csv_files.append(csv_pattern1)

# Pattern 2: EVT_LOC_*.csv
csv_pattern2 = os.path.join(csv_dir, "EVT_LOC_*.csv")
csv_files.extend(glob.glob(csv_pattern2))

if not csv_files:
    print("ERROR: No CSV found for EVT_LOC")
    exit(1)

print(f"Found {len(csv_files)} CSV file(s)")
for csv_file in csv_files:
    print(f"  - {os.path.basename(csv_file)}")
print()

total_loaded = 0
total_rejected = 0

for csv_idx, csv_file in enumerate(sorted(csv_files), 1):
    csv_basename = os.path.basename(csv_file)

    print(f"[{csv_idx}/{len(csv_files)}] Processing: {csv_basename}")

    log_file = f'data_load_logs/EVT_LOC_RELOAD_{csv_idx}.log'
    bad_file = f'data_load_logs/EVT_LOC_RELOAD_{csv_idx}.bad'
    dsc_file = f'data_load_logs/EVT_LOC_RELOAD_{csv_idx}.dsc'

    cmd = [
        'sqlldr',
        'system/sara1daniel@localhost:1521/MXI_VIVA',
        f'control=data_load_scripts/EVT_LOC.ctl',
        f'data={os.path.abspath(csv_file)}',
        f'log={log_file}',
        f'bad={bad_file}',
        f'discard={dsc_file}',
        'errors=999999',
        'skip=1'
    ]

    try:
        # Timeout of 10 minutes for large files
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)

        if result.returncode <= 2:
            # Read log
            if os.path.exists(log_file):
                with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                    log_content = f.read()

                # Extract loaded records
                match = re.search(r'(\d+)\s+Rows successfully loaded', log_content)
                rows_loaded = int(match.group(1)) if match else 0

                # Extract rejected records
                match = re.search(r'(\d+)\s+Rows not loaded due to data errors', log_content)
                rows_rejected = int(match.group(1)) if match else 0

                total_loaded += rows_loaded
                total_rejected += rows_rejected

                print(f"  Loaded: {rows_loaded:,} records")
                if rows_rejected > 0:
                    print(f"  Rejected: {rows_rejected:,} records")

                    # Show first error
                    if 'ORA-' in log_content:
                        errors = re.findall(r'(ORA-\d+:[^\n]+)', log_content)
                        if errors:
                            print(f"  Error: {errors[0][:80]}")
        else:
            print(f"  ERROR (code {result.returncode})")

    except subprocess.TimeoutExpired:
        print(f"  TIMEOUT (>600s)")
    except Exception as e:
        print(f"  EXCEPTION: {e}")

    print()

print("=" * 120)
print("SUMMARY")
print("=" * 120)
print(f"Total loaded:   {total_loaded:>10,}")
print(f"Total rejected: {total_rejected:>10,}")
print()

if total_loaded > 0:
    print(f"[OK] EVT_LOC successfully loaded")
else:
    print(f"[ERROR] EVT_LOC load failed")
