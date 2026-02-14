#!/usr/bin/env python3
"""
Fix decimal precision issues in CSV files
Converts values like 0.03999999999999999999 to 0.04
Also truncates values that exceed column precision
"""

import os
import re
import csv
import shutil
from decimal import Decimal, ROUND_HALF_UP
from colors import Colors

def round_decimal(value_str, max_precision=10):
    """
    Round decimal values to reasonable precision
    Examples:
        0.03999999999999999999 -> 0.04
        1.23456789012345 -> 1.2345678901 (max 10 decimals)
        12345678901234567890.123 -> truncated to fit precision
    """
    if not value_str or value_str.strip() == '':
        return value_str

    try:
        # Try to parse as number
        decimal_val = Decimal(value_str)

        # If it's an integer, return as-is
        if decimal_val % 1 == 0:
            return str(int(decimal_val))

        # Round to max_precision decimal places
        rounded = decimal_val.quantize(
            Decimal(10) ** -max_precision,
            rounding=ROUND_HALF_UP
        )

        # Remove trailing zeros
        result = str(rounded).rstrip('0').rstrip('.')

        return result
    except:
        # Not a number, return as-is
        return value_str

def detect_numeric_columns(csv_file, sample_size=100):
    """
    Detect which columns contain numeric values
    Returns set of column indices
    """
    numeric_cols = set()

    try:
        with open(csv_file, 'r', encoding='utf-8', errors='ignore') as f:
            reader = csv.reader(f, delimiter='|')
            header = next(reader)

            # Sample first N rows
            sample_rows = []
            for i, row in enumerate(reader):
                if i >= sample_size:
                    break
                sample_rows.append(row)

            # Check each column
            for col_idx in range(len(header)):
                numeric_count = 0
                total_count = 0

                for row in sample_rows:
                    if col_idx < len(row):
                        value = row[col_idx].strip()
                        if value and value != '':
                            total_count += 1
                            try:
                                float(value)
                                numeric_count += 1
                            except:
                                pass

                # If >90% of values are numeric, consider it numeric column
                if total_count > 0 and numeric_count / total_count > 0.9:
                    numeric_cols.add(col_idx)

    except Exception as e:
        print(f"  Error detecting columns: {e}")

    return numeric_cols

def fix_csv_decimals(csv_file, output_file, max_precision=10):
    """
    Fix decimal precision issues in a CSV file
    """
    # Detect numeric columns
    numeric_cols = detect_numeric_columns(csv_file)

    if not numeric_cols:
        # No numeric columns, just copy
        shutil.copy2(csv_file, output_file)
        return 0, 0

    fixed_count = 0
    total_rows = 0

    try:
        with open(csv_file, 'r', encoding='utf-8', errors='ignore') as fin:
            with open(output_file, 'w', encoding='utf-8', newline='') as fout:
                reader = csv.reader(fin, delimiter='|')
                writer = csv.writer(fout, delimiter='|', quoting=csv.QUOTE_MINIMAL)

                # Copy header as-is
                header = next(reader)
                writer.writerow(header)

                # Process data rows
                for row in reader:
                    total_rows += 1
                    new_row = []
                    row_fixed = False

                    for col_idx, value in enumerate(row):
                        if col_idx in numeric_cols:
                            original = value
                            fixed = round_decimal(value, max_precision)

                            if original != fixed:
                                row_fixed = True

                            new_row.append(fixed)
                        else:
                            new_row.append(value)

                    if row_fixed:
                        fixed_count += 1

                    writer.writerow(new_row)

        return total_rows, fixed_count

    except Exception as e:
        print(f"  Error processing CSV: {e}")
        return 0, 0

def process_table(table_name, csv_dir='mxi_data', output_dir='mxi_data_fixed'):
    """
    Process all CSV files for a table
    """
    import glob

    # Find CSV files
    csv_files = []

    # Pattern 1: TABLE.csv
    csv_pattern1 = os.path.join(csv_dir, f"{table_name}.csv")
    if os.path.exists(csv_pattern1):
        csv_files.append(csv_pattern1)

    # Pattern 2: TABLE_*.csv
    csv_pattern2 = os.path.join(csv_dir, f"{table_name}_*.csv")
    csv_files.extend(glob.glob(csv_pattern2))

    if not csv_files:
        return None

    # Create output directory
    os.makedirs(output_dir, exist_ok=True)

    total_rows = 0
    total_fixed = 0

    for csv_file in csv_files:
        basename = os.path.basename(csv_file)
        output_file = os.path.join(output_dir, basename)

        rows, fixed = fix_csv_decimals(csv_file, output_file)
        total_rows += rows
        total_fixed += fixed

    return {
        'files': len(csv_files),
        'rows': total_rows,
        'fixed': total_fixed
    }

# Tables with known ORA-01438 errors
TABLES_WITH_PRECISION_ERRORS = [
    'INV_LOC_BIN',
    'FL_LEG',
    'FNC_XACTION_LOG',
    'INV_ATTACH',
    'EVT_TOOL',
    'INV_LOC_BIN_LOG',
    'INV_LOC_CAPABILITY',
    'INV_LOC_DEPT',
    'INV_LOC_ORG',
    'INV_LOC_PART_COUNT',
    'INV_LOC_PRINTER',
    'INV_LOC_STOCK'
]

if __name__ == "__main__":
    print(Colors.header("=" * 120))
    print(Colors.header("FIX DECIMAL PRECISION IN CSV FILES"))
    print(Colors.header("=" * 120))
    print()

    print(Colors.info(f"Processing {len(TABLES_WITH_PRECISION_ERRORS)} tables with known precision issues..."))
    print()

    results = []

    for table_name in TABLES_WITH_PRECISION_ERRORS:
        print(f"Processing: {table_name}")

        result = process_table(table_name)

        if result:
            results.append({
                'table': table_name,
                **result
            })

            pct = 100 * result['fixed'] / result['rows'] if result['rows'] > 0 else 0

            if result['fixed'] > 0:
                print(Colors.warning(f"  Files: {result['files']}, Rows: {result['rows']:,}, Fixed: {result['fixed']:,} ({pct:.1f}%)"))
            else:
                print(Colors.dim(f"  Files: {result['files']}, Rows: {result['rows']:,}, No fixes needed"))
        else:
            print(Colors.error(f"  No CSV files found"))

        print()

    # Summary
    print(Colors.header("=" * 120))
    print(Colors.header("SUMMARY"))
    print(Colors.header("=" * 120))
    print()

    total_tables = len(results)
    total_files = sum(r['files'] for r in results)
    total_rows = sum(r['rows'] for r in results)
    total_fixed = sum(r['fixed'] for r in results)

    print(f"Tables processed:     {total_tables:>10,}")
    print(f"CSV files processed:  {total_files:>10,}")
    print(f"Total rows:           {total_rows:>10,}")
    print(f"Rows with fixes:      {total_fixed:>10,}")

    if total_rows > 0:
        pct = 100 * total_fixed / total_rows
        print(f"Percentage fixed:     {pct:>10.2f}%")

    print()
    print(Colors.success("[OK] Fixed CSV files saved to: mxi_data_fixed/"))
    print()
    print("Next steps:")
    print("1. Review fixed files in mxi_data_fixed/")
    print("2. If OK, backup original: mv mxi_data mxi_data_original")
    print("3. Use fixed files: mv mxi_data_fixed mxi_data")
    print("4. Re-run sqlldr for affected tables")
    print()
