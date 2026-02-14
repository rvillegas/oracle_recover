#!/usr/bin/env python3
"""
Reload missing tables - simplified version without special characters
"""

import subprocess
import os
import glob
import re

csv_dir = 'mxi_data'
ctl_dir = 'data_load_scripts'
log_dir = 'data_load_logs'

# Tables that DON'T exist in DB (exclude from reload)
TABLES_NOT_IN_DB = {
    'LDR_TT_TASK_ACCOUNT', 'LDR_TT_TASK_LICENSE', 'LDR_TT_TASK_EXTENSION',
    'LDR_TT_CHARGE_VENDOR', 'LDR_TT_VENDOR_TAX', 'LDR_TT_HR_SHIFT_PLAN',
    'LDR_TT_OIL_RATES', 'LDR_TT_CHARGE', 'LDR_TT_TAX',
    'REF_USER_TYPE', 'USER_PRIVILEGE_MAP', 'EXT_BATCH_UPLOAD',
    'LIC_DEFN', 'UPG_VERSION', 'UPG_CONFIG_PARM', 'UPG_VERSION_HIST',
    'SHIFT_SHIFT', 'FNC_ACCOUNT', 'TAX'
}

# The 26 tables that were never loaded (ordered by impact)
# EXCLUDING those that do NOT exist in DB
tables_to_load = [
    'EVT_LOC',           # 2,869,149 records
    'EVT_INV',           # 1,822,184
    'EVT_INV_USAGE',     # 388,935
    'INV_CURR_USAGE',    # 272,719
    'INT_ERROR_LOG',     # 245,355
    'INV_INV',           # 169,277
    'FL_LEG_NOTE',       # 117,510
    'FL_LEG_STATUS_LOG', # 117,510
    'EVT_IETM',          # 75,108
    'EVT_ATTACH',        # 33,971
    'FL_LEG',            # 19,443
    'FL_LEG_DISRUPT',    # 14,091
    'FL_LEG_DISRUPT_TYPE', # 14,091
    'IETM_TOPIC',        # 13,385
    'IETM_TOPIC_CARRIER', # 13,385
    'INV_INSTALL',       # 9,154
    'INV_REMOVE',        # 7,588
    'INV_SYNC_QUEUE',    # 5,165
    'INV_PARM_DATA',     # 4,115
    'INV_OIL_STATUS_RATE', # 3,140
    'INV_LOC_STOCK',     # 3,003
    'INV_ADVSRY',        # 2,508
    'INV_ATTACH',        # 2,294
    'EQP_TASK_PANEL',    # 2,215
    'EQP_PART_ROTABLE_ADJUST', # 2,080
    'INV_INV_OEM_ASSMBL', # 1,732
]

# Filter out non-existent tables
tables_to_load = [t for t in tables_to_load if t not in TABLES_NOT_IN_DB]

print("=" * 120)
print("RELOAD OF 26 NEVER-PROCESSED TABLES")
print("=" * 120)
print()
print(f"Total tables to load: {len(tables_to_load)}")
print(f"Estimated: ~6.2 million records")
print()

# Verify .ctl files exist
missing_ctl = []
for table_name in tables_to_load:
    ctl_file = os.path.join(ctl_dir, f'{table_name}.ctl')
    if not os.path.exists(ctl_file):
        missing_ctl.append(table_name)

if missing_ctl:
    print(f"ERROR: {len(missing_ctl)} tables have no .ctl file:")
    for table in missing_ctl:
        print(f"  - {table}")
    print()
    print("Aborting...")
    exit(1)

print("[OK] All .ctl files found")
print()

# Start loading
results = {
    'success': [],
    'partial': [],
    'failed': [],
    'no_csv': []
}

total_loaded = 0
total_rejected = 0

for i, table_name in enumerate(tables_to_load, 1):
    print("=" * 120)
    print(f"[{i}/{len(tables_to_load)}] {table_name}")
    print("=" * 120)

    # Find CSV(s) for this table
    csv_files = []

    # Pattern 1: TABLE.csv
    csv_pattern1 = os.path.join(csv_dir, f"{table_name}.csv")
    if os.path.exists(csv_pattern1):
        csv_files.append(csv_pattern1)

    # Pattern 2: TABLE_*.csv
    csv_pattern2 = os.path.join(csv_dir, f"{table_name}_*.csv")
    csv_files.extend(glob.glob(csv_pattern2))

    if not csv_files:
        print(f"  ERROR: No CSV found for {table_name}")
        results['no_csv'].append(table_name)
        print()
        continue

    print(f"  Found {len(csv_files)} CSV file(s)")
    for csv_file in csv_files:
        print(f"    - {os.path.basename(csv_file)}")
    print()

    # Process each CSV
    table_total_loaded = 0
    table_total_rejected = 0
    had_error = False

    for csv_idx, csv_file in enumerate(csv_files, 1):
        csv_basename = os.path.basename(csv_file)

        if len(csv_files) > 1:
            print(f"  Processing file {csv_idx}/{len(csv_files)}: {csv_basename}")

        ctl_file = os.path.join(ctl_dir, f'{table_name}.ctl')
        log_file = os.path.join(log_dir, f'{table_name}_MISSING.log')
        bad_file = os.path.join(log_dir, f'{table_name}_MISSING.bad')
        dsc_file = os.path.join(log_dir, f'{table_name}_MISSING.dsc')

        # If multiple CSVs, add suffix to log
        if len(csv_files) > 1:
            log_file = os.path.join(log_dir, f'{table_name}_MISSING_{csv_idx}.log')
            bad_file = os.path.join(log_dir, f'{table_name}_MISSING_{csv_idx}.bad')
            dsc_file = os.path.join(log_dir, f'{table_name}_MISSING_{csv_idx}.dsc')

        cmd = [
            'sqlldr',
            'system/sara1daniel@localhost:1521/MXI_VIVA',
            f'control={ctl_file}',
            f'data={os.path.abspath(csv_file)}',
            f'log={log_file}',
            f'bad={bad_file}',
            f'discard={dsc_file}',
            'errors=999999',
            'skip=1'
        ]

        try:
            # Timeout of 5 minutes per file
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

            # SQL*Loader returns 0 (total success), 1 (success with errors), 2 (warnings), 3+ (fatal error)
            if result.returncode <= 2:
                # Read log to get statistics
                if os.path.exists(log_file):
                    with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                        log_content = f.read()

                    # Extract loaded records
                    match = re.search(r'(\d+)\s+Rows successfully loaded', log_content)
                    rows_loaded = int(match.group(1)) if match else 0

                    # Extract rejected records
                    match = re.search(r'(\d+)\s+Rows not loaded due to data errors', log_content)
                    rows_rejected = int(match.group(1)) if match else 0

                    table_total_loaded += rows_loaded
                    table_total_rejected += rows_rejected

                    if rows_loaded > 0:
                        print(f"    [+] Loaded: {rows_loaded:,} records")
                    if rows_rejected > 0:
                        print(f"    [!] Rejected: {rows_rejected:,} records")
                        had_error = True

                        # Show first errors
                        if 'ORA-' in log_content:
                            errors = re.findall(r'(ORA-\d+:[^\n]+)', log_content)
                            if errors:
                                print(f"      Error: {errors[0][:80]}...")

            else:
                print(f"    [X] ERROR (code {result.returncode})")
                had_error = True

        except subprocess.TimeoutExpired:
            print(f"    [X] TIMEOUT (>300s)")
            had_error = True
        except Exception as e:
            print(f"    [X] EXCEPTION: {e}")
            had_error = True

    # Table summary
    print()
    total_loaded += table_total_loaded
    total_rejected += table_total_rejected

    if table_total_loaded > 0 and not had_error:
        print(f"  [OK] {table_name}: {table_total_loaded:,} records loaded successfully")
        results['success'].append((table_name, table_total_loaded, 0))
    elif table_total_loaded > 0 and had_error:
        print(f"  [!!] {table_name}: {table_total_loaded:,} loaded, {table_total_rejected:,} rejected")
        results['partial'].append((table_name, table_total_loaded, table_total_rejected))
    else:
        print(f"  [XX] {table_name}: Completely failed")
        results['failed'].append(table_name)

    print()

# Final summary
print("=" * 120)
print("FINAL SUMMARY")
print("=" * 120)
print()

print(f"Total tables processed:      {len(tables_to_load):>10}")

success_count = len(results['success'])
partial_count = len(results['partial'])
failed_count = len(results['failed'])
no_csv_count = len(results['no_csv'])

print(f"Complete success:            {success_count:>10}")
print(f"Partial load (with rejects): {partial_count:>10}")
print(f"Failures:                    {failed_count:>10}")
print(f"No CSV:                      {no_csv_count:>10}")
print()
print(f"Total records loaded:        {total_loaded:>10,}")
print(f"Total records rejected:      {total_rejected:>10,}")
print()

if results['success']:
    print(f"TABLES WITH COMPLETE SUCCESS ({len(results['success'])}):")
    for table, loaded, _ in results['success']:
        print(f"  [OK] {table:<35} {loaded:>10,} records")
    print()

if results['partial']:
    print(f"TABLES WITH PARTIAL LOAD ({len(results['partial'])}):")
    for table, loaded, rejected in results['partial']:
        pct = 100 * loaded / (loaded + rejected) if (loaded + rejected) > 0 else 0
        print(f"  [!!] {table:<35} {loaded:>10,} loaded, {rejected:>10,} rejected ({pct:.1f}%)")
    print()

if results['failed']:
    print(f"FAILED TABLES ({len(results['failed'])}):")
    for table in results['failed']:
        print(f"  [XX] {table}")
    print()

if results['no_csv']:
    print(f"TABLES WITHOUT CSV ({len(results['no_csv'])}):")
    for table in results['no_csv']:
        print(f"  - {table}")
    print()

print("=" * 120)
print()
print("Next step: Run compare_csv_vs_db_colored.py to verify results")
print()
